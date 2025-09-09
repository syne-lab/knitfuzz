import asyncio
import enum
import json
import optparse
import os
import time
import tomllib

import coredumpy
import tiktoken

from knitsock.llm_session import LLMSession
from knitsock.preprocess import preprocess
from knitsock.prompt_generator import (
    PromptGenerator,
    Templates,
    get_function_schema,
)
from knitsock.utils import get_git_revision_hash
from knitsock.verifier_wrapper import verify


def get_latest_number(output_dir: str) -> int:
    """Get the latest number from filenames in the output directory."""
    latest_num = 0
    for filename in os.listdir(output_dir):
        latest_num = max(latest_num, int(filename.split(".")[0]))
    return latest_num


class Stage(enum.Enum):
    INITIAL_CODE = "initial_code"
    FUZZING_ENTRY = "fuzzing_entry"
    PEER_CODE = "peer_code"


class KnitSockLogger:
    """Logger for KnitSock fuzzing sessions."""

    def __init__(self, output_dir_name: str, lock: asyncio.Lock) -> None:
        self.saved = False
        self.start_time = time.time()
        self.output_dir = f"{os.getcwd()}/output/{output_dir_name}"
        self._log = {}
        self._config: dict[str, object] = {}
        self._code: list[dict[str, object]] = []
        self.good = True
        self._lock = lock

    def llm(self, llm_session: LLMSession) -> None:
        self.llm_session = llm_session

    def config(self, key: str, value: object) -> None:
        if value is None:
            return
        self._config[key] = value

    def record(self, source: str, status: int, err: str, stage: Stage) -> None:
        self._code.append(
            {"source": source, "status": status, "error": err, "stage": stage.value}
        )

    async def save(self) -> None:
        if self.saved:
            return
        self.saved = True
        self.config("time", time.time() - self.start_time)
        input_tokens = 0
        output_tokens = 0
        enc = tiktoken.get_encoding("o200k_base")
        for messages in self.llm_session.log:
            for i, message in enumerate(messages):
                if i == len(messages) - 1:
                    output_tokens += len(enc.encode(message["content"]))
                    break
                if message["role"] != "assistant":
                    input_tokens += 2
                input_tokens += len(enc.encode(message["content"]))
        self.config("input_tokens", input_tokens)
        self.config("output_tokens", output_tokens)
        self.good = self._code[-1]["status"] == 0
        self._log["messages"] = self.llm_session.log
        self._log["config"] = self._config
        self._log["code"] = self._code
        source = None
        peer = None
        for code_entry in reversed(self._code):
            if (
                code_entry["stage"] == Stage.FUZZING_ENTRY.value
                or code_entry["stage"] == Stage.INITIAL_CODE.value
            ):
                source = code_entry["source"]
                break
        for code_entry in reversed(self._code):
            if code_entry["stage"] == Stage.PEER_CODE.value:
                peer = code_entry["source"]
                break
        await self._lock.acquire()
        if self.good:
            good_latest_number = get_latest_number(f"{self.output_dir}/good") + 1
            c_path = f"{self.output_dir}/good/{good_latest_number}"
            peer_path = f"{self.output_dir}/peer/{good_latest_number}"
        else:
            bad_latest_number = get_latest_number(f"{self.output_dir}/bad") + 1
            c_path = f"{self.output_dir}/bad/{bad_latest_number}"
        with open(f"{c_path}.c", "w") as f:
            f.write(source)
            f.write("\n")
        if self.good and peer:
            with open(f"{peer_path}.c", "w") as f:
                f.write(peer)
                f.write("\n")
        with open(f"{c_path}.log.json", "w") as f:
            f.write(json.dumps(self._log, indent=4, sort_keys=True))
        self._lock.release()


class GenerateProcess:
    def __init__(
        self,
        reprompt_time: int,
        llm_session: LLMSession,
        logger: KnitSockLogger,
        function_schemas: list[dict[str, object]],
        call_sequences: list[list[str]],
        domain: str,
        need_peer: bool = False,
    ):
        self.reprompt_time = reprompt_time
        self.llm_session = llm_session
        self.logger = logger
        self.function_schemas = function_schemas
        self.call_sequences = call_sequences
        self.domain = domain
        self.need_peer = need_peer

    async def generate(
        self,
        pg: PromptGenerator,
        stage: Stage,
    ):
        messages = pg.generate_prompt()
        function_names = (
            tuple(f["name"] for f in self.function_schemas)
            if stage != Stage.PEER_CODE
            else None
        )
        for t in range(self.reprompt_time):
            output = await self.llm_session.inference(messages)
            source_code = preprocess(output["content"])
            status, err = await verify(source_code, function_names)
            self.logger.record(source_code, status, err, stage)
            if t > 0:
                res = self.llm_session.context[-1]
                new_context = self.llm_session.context[:-3]
                new_context.append(res)
                self.llm_session.context = new_context
            if status == 0:
                self.logger.config(stage.value + "_trial", t)
                return
            else:
                pg = PromptGenerator(
                    template=Templates.ErrorTemplate,
                    error=err,
                )
                messages = pg.generate_prompt()
        self.logger.config(stage.value + "_trial", t)
        await self.logger.save()

    async def stage_1_generate_initial_code(self, template: str) -> bool:
        """Stage 1: Generate initial code structure."""
        pg = PromptGenerator(
            template=Templates.from_str(template),
            domain=self.domain,
            function_schemas=self.function_schemas,
            call_sequences=self.call_sequences,
        )
        await self.generate(
            pg,
            Stage.INITIAL_CODE,
        )
        return self.logger.good

    async def stage_2_fill_fuzzing_entrypoints(self) -> bool:
        """Stage 2: Fill the code with fuzzing entrypoint functions."""
        if not self.logger.good:
            return False

        pg_fill = PromptGenerator(
            template=Templates.FillTemplate,
            need_peer=self.need_peer,
        )
        await self.generate(
            pg_fill,
            stage=Stage.FUZZING_ENTRY,
        )
        return self.logger.good

    async def stage_3_generate_peer_if_needed(self) -> bool:
        """Stage 3: Generate peer code if needed."""
        if not self.logger.good:
            return False

        if not self.need_peer:
            return self.logger.good

        self.llm_session.context = []
        pg_peer = PromptGenerator(
            template=Templates.PeerTemplate,
            code=self.logger._code[-1]["source"],
        )
        await self.generate(
            pg_peer,
            stage=Stage.PEER_CODE,
        )
        return self.logger.good


async def main() -> None:
    """Main function to run the KnitSock fuzzer.

    Configuration is loaded from config.toml file.
    """
    coredumpy.patch_except(directory="./dumps")
    parser = optparse.OptionParser()
    parser.add_option("-o", "--output_dir", dest="output_dir")
    opts, args = parser.parse_args()
    with open("./config.toml", "rb") as f:
        config_toml = tomllib.load(f)
        llm = config_toml.get("llm", "openai:gpt-5-mini")
        tcount = config_toml.get("tcount", 300)
        reprompt_time = config_toml.get("reprompt_time", 3)
        template = config_toml.get("template", "Include")
        function_dataset_path = config_toml.get(
            "function_dataset_path", "config/knitsock/common/random_9.json"
        )
        domain_dataset_path = config_toml.get(
            "domain_dataset_path", "config/knitsock/common/communication_domain.json"
        )
        temperature = config_toml.get("temperature", 1.0)
        output_dir = config_toml.get("output_dir", "default")
        # Change according to your usage tiers of the LLM service
        # batch_size of 1 needs at most 5 RPM, 10000 TPM
        # but always smaller than tcount
        batch_size = config_toml.get("batch_size", 15)
        if opts.output_dir:
            output_dir = opts.output_dir

    os.makedirs(f"{os.getcwd()}/output/{output_dir}/good", exist_ok=True)
    os.makedirs(f"{os.getcwd()}/output/{output_dir}/bad", exist_ok=True)
    os.makedirs(f"{os.getcwd()}/output/{output_dir}/peer", exist_ok=True)

    print(f"Using {llm}")
    commit_hash = get_git_revision_hash()
    domain_dataset = retrieve_domain_info(domain_dataset_path)

    async def gen(domain, need_peer, lock, task_i) -> bool:
        logger = KnitSockLogger(output_dir, lock)
        llm_session = LLMSession()
        llm_session.default(
            model=llm,
            temperature=temperature,
            max_tokens=16384,
        )
        logger.llm(llm_session)
        logger.config("llm", llm)
        logger.config("reprompt", reprompt_time)
        logger.config("template", template)
        logger.config("function_dataset_path", function_dataset_path)
        logger.config("domain_dataset_path", domain_dataset_path)
        logger.config("temperature", temperature)
        logger.config("i", task_i)
        logger.config("commit_hash", commit_hash)

        function_schemas, call_sequences = retrieve_function_info(
            function_dataset_path, task_i
        )

        logger.config("function_names", [f["name"] for f in function_schemas])
        logger.config("call_sequences", call_sequences)
        logger.config("domain", domain)
        logger.config("need_peer", need_peer)

        # Three-stage generation process
        proc = GenerateProcess(
            reprompt_time,
            llm_session,
            logger,
            function_schemas,
            call_sequences,
            domain,
            need_peer,
        )

        # Stage 1: Generate initial code structure
        await proc.stage_1_generate_initial_code(template=template)

        # Stage 2: Fill code with fuzzing entrypoint functions
        await proc.stage_2_fill_fuzzing_entrypoints()

        # Stage 3: Generate peer code if needed
        await proc.stage_3_generate_peer_if_needed()

        await logger.save()

        return logger.good

    for domain_entry in domain_dataset:
        print(f"Processing domain: {domain_entry['domain']}", flush=True)
        function_dataset_index = 0
        count = 0
        need_peer = domain_entry.get("peer", False)
        while count < tcount:
            # Determine current batch size based on how close we are to tcount
            remaining_good = tcount - count
            current_batch_size = min(batch_size, remaining_good)

            print(
                f"- {time.asctime()} Iteration ({function_dataset_index}:{function_dataset_index + current_batch_size}) begins",
                flush=True,
            )

            alock = asyncio.Lock()
            time_start = time.time()

            # Create tasks for current batch, distributing domains evenly
            tasks: list[asyncio.Task[bool]] = []
            async with asyncio.TaskGroup() as tg:
                for batch_idx in range(current_batch_size):
                    tasks.append(
                        tg.create_task(
                            gen(
                                domain_entry["domain"],
                                need_peer,
                                alock,
                                function_dataset_index + batch_idx,
                            )
                        )
                    )
            for task in tasks:
                if task.result():
                    count += 1

            time_end = time.time()
            print(
                f"- {time.asctime()} Iteration ({function_dataset_index}:{function_dataset_index + current_batch_size}) completed in {time_end - time_start:.2f} seconds",
                flush=True,
            )
            function_dataset_index += current_batch_size


def retrieve_domain_info(domain_dataset_path):
    with open(domain_dataset_path) as f:
        domain_dataset = json.load(f)
        domain_dataset = list(filter(lambda x: x["enabled"], domain_dataset))
        return domain_dataset


def retrieve_function_info(function_dataset_path, i):
    with open(function_dataset_path) as f:
        function_dataset = json.load(f)
        if i > len(function_dataset):
            raise ValueError(
                "Index out of range. Please regenerate the dataset using tools/function_dataset_generator.py."
            )
        function_schemas = [
            get_function_schema(function_name)
            for function_name in function_dataset[i]["functions"]
        ]
        call_sequences = function_dataset[i]["call_sequences"]
    return function_schemas, call_sequences


if __name__ == "__main__":
    asyncio.run(main())

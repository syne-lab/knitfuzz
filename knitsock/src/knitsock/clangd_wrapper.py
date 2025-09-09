import asyncio
import logging
import re
import shutil
import tempfile
from asyncio import Future
from collections.abc import Callable

import attrs
from lsprotocol import types
from pygls.exceptions import JsonRpcMethodNotFound
from pygls.lsp.client import BaseLanguageClient
from pygls.protocol import LanguageServerProtocol, default_converter

from knitsock.clangd_fetcher import install_latest

logger = logging.getLogger(__name__)


class LanguageClientProtocol(LanguageServerProtocol):
    """An extended protocol class with extra methods that are useful for testing."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self._notification_futures = {}

    def _handle_notification(self, method_name, params):
        if method_name == types.CANCEL_REQUEST:
            self._handle_cancel_notification(params.id)
            return

        future = self._notification_futures.pop(method_name, None)
        if future:
            future.set_result(params)

        try:
            handler = self._get_handler(method_name)
            self._execute_notification(handler, params)
        except (KeyError, JsonRpcMethodNotFound):
            logger.warning("Ignoring notification for unknown method '%s'", method_name)
        except Exception:
            logger.exception(
                "Failed to handle notification '%s': %s", method_name, params
            )

    def wait_for_notification(self, method: str, callback: Callable | None = None):
        future: Future = Future()
        if callback:

            def wrapper(future: Future):
                result = future.result()
                if callback:
                    callback(result)

            future.add_done_callback(wrapper)

        self._notification_futures[method] = future
        return future

    def wait_for_notification_async(self, method: str):
        future = self.wait_for_notification(method)
        return asyncio.wrap_future(future)


class LanguageClient(BaseLanguageClient):
    """Language client used to drive test cases."""

    def __init__(
        self,
        protocol_cls: type[LanguageServerProtocol] = LanguageClientProtocol,
        *args,
        **kwargs,
    ):
        super().__init__(
            "pygls-test-client",
            "v1",
            protocol_cls=protocol_cls,
            *args,  # noqa: B026
            **kwargs,
        )

        self.diagnostics: dict[str, list[types.Diagnostic]] = {}
        """Used to hold any recieved diagnostics."""

        self.messages: list[types.ShowMessageParams] = []
        """Holds any received ``window/showMessage`` requests."""

        self.log_messages: list[types.LogMessageParams] = []
        """Holds any received ``window/logMessage`` requests."""

    async def wait_for_notification(self, method: str):
        """Block until a notification with the given method is received.

        Parameters
        ----------
        method
           The notification method to wait for, e.g. ``textDocument/publishDiagnostics``
        """
        return await self.protocol.wait_for_notification_async(method)


@attrs.define
class ClangdPublishDiagnosticsClientCapabilities(
    types.PublishDiagnosticsClientCapabilities
):
    code_actions_inline: bool | None = attrs.field(
        validator=attrs.validators.optional(attrs.validators.instance_of(bool)),
        default=None,
    )


async def clangd_get_diagnostics(
    exe_path: str, source: str, helper_path: str, *args, **kwargs
):
    client = LanguageClient(converter_factory=default_converter)

    @client.feature(types.TEXT_DOCUMENT_PUBLISH_DIAGNOSTICS)
    def publish_diagnostics(
        client: LanguageClient, params: types.PublishDiagnosticsParams
    ):
        client.diagnostics[params.uri] = params.diagnostics

    @client.feature(types.WINDOW_LOG_MESSAGE)
    def log_message(client: LanguageClient, params: types.LogMessageParams):
        client.log_messages.append(params)

        levels = ["ERROR: ", "WARNING: ", "INFO: ", "LOG: "]
        log_level = levels[params.type.value - 1]

        print(log_level, params.message)

    @client.feature(types.WINDOW_SHOW_MESSAGE)
    def show_message(client: LanguageClient, params):
        client.messages.append(params)

    await client.start_io(exe_path, *args, **kwargs)

    tmp_dir = tempfile.mkdtemp(prefix="knitfuzz-out-")

    # Initialize the server
    response = await client.initialize_async(
        types.InitializeParams(
            capabilities=types.ClientCapabilities(
                text_document=types.TextDocumentClientCapabilities(
                    code_action=types.CodeActionClientCapabilities(
                        code_action_literal_support=types.CodeActionClientCapabilitiesCodeActionLiteralSupportType(
                            code_action_kind=types.CodeActionClientCapabilitiesCodeActionLiteralSupportTypeCodeActionKindType(
                                value_set=[
                                    "",
                                    "quickfix",
                                    "refactor",
                                    "refactor.extract",
                                    "refactor.inline",
                                    "refactor.rewrite",
                                    "source",
                                    "source.organizeImports",
                                ]
                            ),
                        ),
                        # data_support=True,
                        # disabled_support=True,
                        # dynamic_registration=True,
                        # honors_change_annotations=False,
                        is_preferred_support=True,
                        # resolve_support=types.CodeActionClientCapabilitiesResolveSupportType(
                        #     properties=["edit"]
                        # )
                    ),
                    # diagnostic=types.DiagnosticClientCapabilities(
                    #     dynamic_registration=True,
                    #     related_document_support=False
                    # ),
                    # publish_diagnostics=types.PublishDiagnosticsClientCapabilities(
                    #     code_description_support=True,
                    #     data_support=True,
                    #     related_information=True,
                    #     tag_support=types.PublishDiagnosticsClientCapabilitiesTagSupportType(
                    #         value_set=[types.DiagnosticTag.Unnecessary, types.DiagnosticTag.Deprecated]
                    #     ),
                    #     version_support=False,
                    # )
                ),
                workspace=types.WorkspaceClientCapabilities(
                    apply_edit=True,
                    execute_command=types.ExecuteCommandClientCapabilities(
                        dynamic_registration=True
                    ),
                ),
            ),
            workspace_folders=[
                types.WorkspaceFolder(
                    uri=f"file://{tmp_dir}",
                    name=f"{tmp_dir}",
                ),
            ],
        )
    )

    assert response is not None

    with open(f"{tmp_dir}/<stdin>", "w") as f:
        f.write(source)

    dot_clangd = f'CompileFlags:\n  Add: ["-I{helper_path}"]\n'
    with open(f"{tmp_dir}/.clangd", "w") as f:
        f.write(dot_clangd)

    client.text_document_did_open(
        types.DidOpenTextDocumentParams(
            text_document=types.TextDocumentItem(
                uri=f"file://{tmp_dir}/sample.c",
                language_id="c",
                version=1,
                text=source,
            )
        )
    )

    while client.diagnostics.get(f"file://{tmp_dir}/sample.c") is None:
        await client.wait_for_notification("textDocument/publishDiagnostics")

    code = 0
    for diagnostic in client.diagnostics[f"file://{tmp_dir}/sample.c"]:
        if diagnostic.severity == types.DiagnosticSeverity.Error:
            code = 1
        if "Suspicious usage" in diagnostic.message:
            code = 1
        diagnostic.message = re.sub(r"sample\.c:\d+:\d+: ", "", diagnostic.message)
        diagnostic.message = diagnostic.message.replace("\n\n", "\n")
        line = source.split("\n")[diagnostic.range.start.line]
        serverity = (
            diagnostic.severity.name.lower()
            if diagnostic.severity is not None
            else "info"
        )
        result = f"Traceback:\n  line {diagnostic.range.start.line + 1}:\n    {line.strip()}\n{serverity}: {diagnostic.message} [{diagnostic.code}]"
        fixes = await client.text_document_code_action_async(
            types.CodeActionParams(
                text_document=types.TextDocumentIdentifier(
                    uri=f"file://{tmp_dir}/sample.c"
                ),
                range=diagnostic.range,
                context=types.CodeActionContext(
                    diagnostics=[diagnostic],
                    only=[types.CodeActionKind.QuickFix],
                    trigger_kind=types.CodeActionTriggerKind.Invoked,
                ),
            )
        )
        preferred_fix = None if len(fixes) == 0 else fixes[0]
        for fix in fixes:
            if fix.is_preferred:
                preferred_fix = fix
                break

        if preferred_fix:
            edit_range = preferred_fix.edit.changes[f"file://{tmp_dir}/sample.c"][
                0
            ].range

        result += (
            f"\nLine {edit_range.start.line + 1}:{edit_range.start.character}: note: {preferred_fix.title}"
            if preferred_fix
            else ""
        )

        yield code, result

    await client.shutdown_async(None)
    client.exit(None)

    await client.stop()

    shutil.rmtree(tmp_dir)


async def _module_main():
    from knitsock.utils import get_project_root

    async for msg in clangd_get_diagnostics(
        install_latest(),
        '#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include <sys/socket.h>\n#include <unistd.h>\n\n#define BUFSIZE 1024\n#define MAX_FUZZ_LEN 256\n\nint main() {\n    int sockfd;\n    struct sockaddr_in server_addr;\n    char buffer[BUFSIZE];\n    int server_port = 8888;\n\n    // Create a socket\n    if ((sockfd = socket(AF_INET, SOCK_STREAM, 0)) < 0) {\n        perror("Socket creation failed");\n        exit(EXIT_FAILURE);\n    }\n\n    // Initialize server address structure\n    memset(&server_addr, 0, sizeof(server_addr));\n    server_addr.sin_family = AF_INET;\n    server_addr.sin_addr.s_addr = inet_addr("127.0.0.1");\n    server_addr.sin_port = htons(server_port);\n\n    // Connect to server\n    if (connect(sockfd, (struct sockaddr *)&server_addr, sizeof(server_addr)) < 0) {\n        perror("Connection failed");\n        exit(EXIT_FAILURE);\n    }\n\n    // Fuzz the recv function\n    srand(time(NULL));\n    for (int i = 0; i < MAX_FUZZ_LEN; i++) {\n        size_t length = rand() % BUFSIZE;\n        int flags = rand() % 4; // Choose a random value for flags\n\n        ssize_t bytes_recv = recv(sockfd, buffer, length, flags);\n\n        if (bytes_recv < 0) {\n            perror("recv failed");\n            exit(EXIT_FAILURE);\n        }\n\n        printf("Received %ld bytes of data\\n", bytes_recv);\n    }\n\n    // Close the socket\n    close(sockfd);\n\n    return 0;\n}\n',
        str(get_project_root()) + "/helper",
    ):
        print(msg[1])


if __name__ == "__main__":
    asyncio.run(_module_main())

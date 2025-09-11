from typing import NotRequired, TypedDict


class Instruction(TypedDict):
    sys: NotRequired[str]
    user: str


instructions: dict[str, Instruction] = {
    "flex": {
        "sys": """
You are an expert C programmer specializing in Linux kernel testing.
Think step by step to solve the task assigned by the user.
You are writing a complex C program that helps identify potential bugs or edge cases in the Linux kernel.
You can think before writing the code but you should only output the final complete code (not patch) in a **single** markdown fenced code block.
Do not include more than one code blocks in your response.
""".lstrip(),
        "user": """
Task: Generate a complex C program.

The program should:
- Never use third-party headers or libraries such as bluez.
- Use only raw Linux system calls.
- Enumerate valid socket types for this domain using the socket() function.
- Functions mentioned above are all defined in the glibc, do not call raw system calls or declare these functions yourself.
- All socket operations mentioned in the previous requirement should be included in the code.
- Do not abort the program if an error occurs, make sure as many operations as possible are executed.
- Targeting the {domain} domain.
- Perform socket operations using {funcs}.
""".lstrip(),
    },
    "fixed": {
        "sys": """
You are an expert C programmer specializing in Linux kernel testing.
Think step by step to solve the task assigned by the user.
You are writing a complex C program that helps identify potential bugs or edge cases in the Linux kernel.
You can think before writing the code but you should only output the final complete code (not patch) in a **single** markdown fenced code block.
Do not include more than one code blocks in your response.
""".lstrip(),
        "user": """
Task: Generate a complex C program.

The program should:
- Never use third-party headers or libraries such as bluez.
- Use only raw Linux system calls.
- Enumerate valid socket types for this domain using the socket() function.
- Functions mentioned above are all defined in the glibc, do not call raw system calls or declare these functions yourself.
- All socket operations mentioned in the previous requirement should be included in the code.
- Do not abort the program if an error occurs, make sure as many operations as possible are executed.
- Targeting the {domain} domain.
- Perform socket operations including {funcs} and should strictly follow the given sequence.
""".lstrip(),
    },
    "peer": {
        "sys": """
You are an expert C programmer specializing in Linux kernel testing.
Think step by step to solve the task assigned by the user.
You can think before writing the code but you should only output the final complete code (not patch) in a **single** markdown fenced code block.
Do not include more than one code blocks in your response.
""".lstrip(),
        "user": """
Generate a program that serves as the peer of the following program that can establish a connection and communicate with it.
Make sure the program does not terminate and can handle multiple connections.
NEVER include the fuzz entrypoint function `fuzz()` and fuzz header "fuzz.h" in the code.
```c
{code}
```
""".lstrip(),
    },
    "fill": {
# Requesting to 127.0.0.1 is not contradicting to our claim.
# Dummy creates several DNAT rules: e.g. -d 127.0.0.1 -j DNAT --to-destination 10.191.98.10
        "user": """
An fuzzing entrypoint function which is already implemented in #include "fuzz.h" is provided to fill the buffer with fuzz data.
```c
// This function will fill the buffer with the fuzz data.
void fuzz(void * buffer, int size);
```

- Add `#include "fuzz.h"` to the code.
- Fill the critical memory locations that are going to be passed to syscalls so that it will be suitable for kernel fuzzing.
- If there is already something like `fuzz` in the code, replace it with the provided function.
- Insert multiple `setsockopt` calls where `level` and `optname` are provided by the fuzzing entrypoint function.
- Make sure you fix the address to any (0.0.0.0) for IPv4, (::) for IPv6 without fuzzing it if the domain is applicable when binding.
- Make sure you request to localhost (127.0.0.1) for IPv4 or (::1) for IPv6 without fuzzing it if the domain is applicable when connecting.
{port_requirement}
- Make sure you output the entire code not just the patch.
""".lstrip(),
    },
}

random_requirement = "- Make sure you randomize the port used in the socket operations using the provided fuzzing entrypoint function."
fixed_requirement = "- Make sure you configure the port to a fixed value without fuzzing it in the socket operations."

compilation_error_template = """
The program you wrote either does not compile or follow the requirements.
Please check the error message and generate a fixed C program.
Think step by step and only wrap the fixed code in markdown fenced code blocks.
{error_message}
""".lstrip()

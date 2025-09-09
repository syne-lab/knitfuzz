# How to use the call verifier using docker

1. git clone the repo

2. Go to the repo directory, then build a new docker image using:
  
      ```
        $ docker build -t=call-verifier:llvm-13 .
      ```

**WARNING**: running a `docker build` more than once will cause the
older image to become dangling (i.e., no name like `<none>`). You can remove the older image as 
`docker image prune` or `docker image IMAGE_ID`. 



3. Run a container as follows:


      docker run --rm --hostname=call-verifier  -v ${PWD}:/host -w  /call-verifier call-verifier:llvm-13 COMMAND


COMMAND can be:

- Build a bitcode for, e.g., `input_for_cc.c`
         
        /bin/clang-13 -I /call-verifier/include -emit-llvm -c -O0
        -Xclang -disable-O0-optnone /host/<path-to-input-file> -o
        /host/<path-to-input-bitcode>

      
        /bin/clang-13 -I /call-verifier/include -emit-llvm -c -O0
        -Xclang -disable-O0-optnone /host/inputs/input_for_cc.c -o
        /host/inputs/input_for_cc.bc



- Checking a function, e.g., `foo`


      /call-verifier/build/bin/callverifier /host/<path_to_input_bitcode> <function_name>

      /call-verifier/build/bin/callverifier /host/inputs/input_for_cc.bc foo


## Sample docker run commands

### Build a bitcode 

    $ docker run --rm --hostname=call-verifier  -v ${PWD}:/host -w /call-verifier call-verifier:llvm-13 /bin/clang-13 -I /call-verifier/include -emit-llvm -c -O0 -Xclang -disable-O0-optnone /host/inputs/input_for_cc.c -o /host/inputs/input_for_cc.bc

You expect to find a bitcode file at `$PWD/inputs/input_for_cc.bc`

### Test a bitcode 

    $ docker run --rm --hostname=call-verifier  -v ${PWD}:/host -w /call-verifier call-verifier:llvm-13 /call-verifier/build/bin/callverifier /host/inputs/input_for_cc.bc foo

You are expect to see the following outcome:

``` 
foo is present: yes
```

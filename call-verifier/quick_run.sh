#!/bin/bash 

set -e 


INPUT_C="inputs/input_for_cc.c"
INPUT_BC="input_for_bc.c"


## XXX:Assuming you have already built the project


cd build/

${LLVM13_DIR}/bin/clang -I ../../include -emit-llvm -c -O0 -Xclang -disable-O0-optnone ../inputs/input_for_cc.c


${LLVM13_DIR}/bin/opt -load-pass-plugin ./lib/libSockCallVerifier.so -passes="sockcall" -disable-output input_for_cc.bc


echo "Now using the executable.... "
./bin/callverifier input_for_cc.bc foo


cd ../

#!/bin/bash

set -e

BUILD_LOC=build
SRC_LOC=..
LLVM_DIR="${LLVM13_DIR}"

# SYM_LOC=build

rm -rf ${BUILD_LOC}
mkdir ${BUILD_LOC}
# ln -sf ${BUILD_LOC} ${SYM_LOC}

cd ${BUILD_LOC}
cmake -DLT_LLVM_INSTALL_DIR=${LLVM_DIR} -DCMAKE_EXPORT_COMPILE_COMMANDS=ON ${SRC_LOC}
make

echo "Full build successful"

##read -r -p "Want to run test? [y/N] " response
##case "$response" in
##    [yY][eE][sS]|[yY])
##        echo "running test using lit"
##        lit ./test
##        ;;
##    *)
##        echo "no testing done"
##        ;;
##esac

cd ${SRC_LOC}

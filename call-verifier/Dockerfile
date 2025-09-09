# =============================================================================
# An Ubuntu docker file for call-verifier. Clones and builds call-verifier.
# It uses the precompiled LLVM packages from Ubuntu.
#
# USAGE:
# ```bash
#
# docker build -t=call-verifier:llvm-13 .
# docker run --rm -it --hostname=call-verifier call-verifier:llvm-13 /bin/bash
#
# For advance run, check README.md
# ```
# =============================================================================

FROM ubuntu:22.04 as base

ENV LLVM_DIR /usr/lib/llvm-13/
ENV REPO_DIR /call-verifier

# 1. INSTALL DEPENDENCIES
# As `tzdata` gets installed automatically (AFAIK, Python depends on it), it
# will interrupt the set-up with a question about the time-zone to use. However,
# this is a non-interactive sessions and that won't work. Work around it by
# setting the time-zone here.
ENV TZ=America/New_York
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone
RUN apt-get update && apt-get install -y \
    git \
    cmake \
    ninja-build \
    build-essential \
    python3-minimal python3-pip\
    wget \
    software-properties-common \
    && rm -rf /var/lib/apt/lists/*

RUN wget -O - https://apt.llvm.org/llvm-snapshot.gpg.key | apt-key add -
RUN apt-add-repository "deb http://apt.llvm.org/$(lsb_release -cs)/ llvm-toolchain-$(lsb_release -cs)-13 main"
RUN apt-get update
RUN apt-get install -y llvm-13 llvm-13-dev llvm-13-tools clang-13
RUN apt-get install -y python3-setuptools

# 2. INSTALL LIT
RUN pip3 install lit


# 3. Get Call-verifier REPO 
FROM base AS build

COPY . $REPO_DIR

# # 4. BUILD AND RUN HELLO-WORLD
# RUN mkdir -p $REPO_DIR/hello-world-build \
#     && cd $REPO_DIR/hello-world-build \
#     && cmake -G Ninja -DLT_LLVM_INSTALL_DIR=$LLVM_DIR ../HelloWorld \
#     && ninja
# RUN cd $REPO_DIR/hello-world-build && /usr/bin/clang-13 -S -O1 -emit-llvm ../inputs/input_for_hello.c -o input_for_hello.ll
# RUN cd $REPO_DIR/hello-world-build && /usr/bin/opt-13 -load-pass-plugin ./libHelloWorld.so -passes=hello-world -disable-output input_for_hello.ll 2>&1 | grep "(llvm-tutor) Hello from: foo"

# 5. BUILD AND RUN LLVM-TUTOR
RUN mkdir -p $REPO_DIR/build \
    && cd $REPO_DIR/build \
    && cmake -DCMAKE_BUILD_TYPE=Release -DLT_LLVM_INSTALL_DIR=$LLVM_DIR -DCMAKE_EXPORT_COMPILE_COMMANDS=ON ../ \
    && make -j $(nproc --all) 

# 6. Quick test
RUN cd $REPO_DIR/build \
    && $LLVM_DIR/bin/clang -I ../../include -emit-llvm -c -O0 -Xclang -disable-O0-optnone ../inputs/input_for_cc.c \
    && $LLVM_DIR/bin/opt -load-pass-plugin ./lib/libSockCallVerifier.so -passes="sockcall" -disable-output input_for_cc.bc \
    && echo "Now using the executable.... " \
    && ./bin/callverifier input_for_cc.bc foo

WORKDIR $REPO_DIR

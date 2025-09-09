FROM scratch

ADD knitafl-rootfs.tar.gz /

RUN apt update && apt install -y clang-16 llvm-16-dev make meson ninja-build pkg-config

ENV PATH="/usr/lib/llvm-16/bin:$PATH"

CMD ["/bin/bash"]

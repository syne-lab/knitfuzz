mkfile_path := $(abspath $(lastword $(MAKEFILE_LIST)))
current_dir := $(shell dirname $(mkfile_path))
rootless := $(shell docker info 2>/dev/null | grep "rootless" > /dev/null && echo 1 || echo 0)

LINUX_VERSION := 6.12.42
LINUX_VERSION_X := $(shell echo $(LINUX_VERSION) | cut -d. -f1)
DEBIAN_RELEASE := bookworm

AFL_VERSION := 4.32c


.PHONY: AFLplusplus
AFLplusplus: AFLplusplus/README.md

AFLplusplus/README.md:
	git clone --depth 1 --branch v$(AFL_VERSION) https://github.com/AFLplusplus/AFLplusplus

.PHONY: image
image: image/$(DEBIAN_RELEASE).img

image/$(DEBIAN_RELEASE).img:
	cd image && bash create-image.sh --feature full --distribution $(DEBIAN_RELEASE)
	echo "$(DEBIAN_RELEASE)" > image/release

image/context/knitafl-rootfs.tar.gz: image/$(DEBIAN_RELEASE).img
	mkdir -p image/context
	sudo tar -czpf image/context/knitafl-rootfs.tar.gz -C image/$(DEBIAN_RELEASE) .

ifeq ($(rootless), 0)
workspace/bin/dummy: workspace/bin/afl-fuzz workspace/bin/fuzzdriver workspace/bin/seed workspace/lib/libnomutate.so
	docker run --rm -v $(current_dir):/root knitafl-rootfs /bin/bash -c "chown -R $(shell id -u):$(shell id -g) /root/workspace"
	mkdir -p workspace/include workspace/inp/init workspace/out workspace/targets
	workspace/bin/seed 20 > workspace/inp/init/01.txt
	cp seed/keep/* workspace/inp/init/
	CGO_ENABLED=0 go build -o workspace/bin/dummy ./dummy
else
workspace/bin/dummy: workspace/bin/afl-fuzz workspace/bin/fuzzdriver workspace/bin/seed workspace/lib/libnomutate.so
	mkdir -p workspace/include workspace/inp/init workspace/out workspace/targets
	workspace/bin/seed 20 > workspace/inp/init/01.txt
	cp seed/keep/* workspace/inp/init/
	CGO_ENABLED=0 go build -o workspace/bin/dummy ./dummy
endif

linux/README:
	wget https://cdn.kernel.org/pub/linux/kernel/v$(LINUX_VERSION_X).x/linux-$(LINUX_VERSION).tar.gz
	tar -zxf linux-$(LINUX_VERSION).tar.gz
	mv linux-$(LINUX_VERSION) linux
	rm linux-$(LINUX_VERSION).tar.gz

linux/.config: linux/README
	cp fuzz.config linux/kernel/configs/fuzz.config
	cp net.config linux/kernel/configs/net.config
	$(MAKE) -C linux defconfig
	$(MAKE) -C linux kvm_guest.config
	$(MAKE) -C linux fuzz.config
	$(MAKE) -C linux net.config


linux/arch/x86/boot/bzImage: linux/README linux/.config
	$(MAKE) -C linux

AFLplusplus/compile_commands.json: AFLplusplus/README.md
	$(MAKE) -C AFLplusplus clean
	STATIC=1 intercept-build $(MAKE) -C AFLplusplus
	mv compile_commands.json AFLplusplus

.PHONY: build-docker-images
build-docker-images: image/context/knitafl-rootfs.tar.gz
	docker image ls knitafl-rootfs | grep knitafl-rootfs || docker build -t knitafl-rootfs -f ./image/Dockerfile ./image/context

workspace/bin/fuzzdriver: build-docker-images
	mkdir -p workspace/bin
	docker run --rm -v $(current_dir):/root knitafl-rootfs /bin/bash -c "cd /root/driver && meson setup --buildtype release /tmp/driver && meson compile -C /tmp/driver && meson install -C /tmp/driver"

workspace/bin/seed: build-docker-images
	mkdir -p workspace/bin
	docker run --rm -v $(current_dir):/root knitafl-rootfs /bin/bash -c "cd /root/seed && meson setup --buildtype release /tmp/seed && meson compile -C /tmp/seed && meson install -C /tmp/seed"

workspace/lib/libnomutate.so: build-docker-images AFLplusplus/README.md
	mkdir -p workspace/lib
	docker run --rm -v $(current_dir):/root knitafl-rootfs /bin/bash -c "cd /root/custom_mutator && meson setup /tmp/libnomutate && meson compile -C /tmp/libnomutate && meson install -C /tmp/libnomutate"

workspace/bin/afl-fuzz: build-docker-images AFLplusplus/README.md
	docker run --rm -v $(current_dir):/root knitafl-rootfs /bin/bash -c "CODE_COVERAGE=1 $(MAKE) -C /root/AFLplusplus"
	docker run --rm -v $(current_dir):/root knitafl-rootfs /bin/bash -c "PREFIX=/root/workspace $(MAKE) -C /root/AFLplusplus install"
	docker run --rm -v $(current_dir):/root knitafl-rootfs /bin/bash -c "rm -r /root/workspace/share"

.PHONY: workspace linux testbed clean clean-rootfs fuzz compact
workspace: workspace/bin/dummy

linux: linux/arch/x86/boot/bzImage

testbed: linux/arch/x86/boot/bzImage image/$(DEBIAN_RELEASE).img workspace

clean: clean-rootfs
	rm -rf AFLplusplus linux
	rm -rf workspace

clean-rootfs:
	sudo rm -rf image/$(DEBIAN_RELEASE)
	rm -rf image/$(DEBIAN_RELEASE).img image/$(DEBIAN_RELEASE).id_rsa image/$(DEBIAN_RELEASE).id_rsa.pub image/*.img image/context/*.tar.gz image/*.qcow2
	docker image rm knitafl-rootfs

fuzz: testbed
	python run.py

compact: linux/arch/x86/boot/bzImage
	find linux/ -name "*.o" -type f -prune -exec rm {} +
	find linux/ -name "*.a" -type f -prune -exec rm {} +
	
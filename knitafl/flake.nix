{
  description = "A very basic flake";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-24.11";
  };

  outputs = { self, nixpkgs }:
    let 
      system = "x86_64-linux";
      lib = nixpkgs.lib;
      debootstrapBinPath = lib.makeBinPath (with pkgs; [
        binutils
        bzip2
        coreutils
        dpkg
        gawk
        gnugrep
        gnupg1
        gnused
        gnutar
        gzip
        perl
        wget
        xz
        util-linux
      ]);
      pkgs = import nixpkgs { inherit system; overlays = [
        (final: prev: {
          debootstrap = prev.debootstrap.overrideAttrs (old: {
            installPhase = ''
                runHook preInstall

                substituteInPlace debootstrap \
                  --replace 'CHROOT_CMD="chroot '  'CHROOT_CMD="${pkgs.coreutils}/bin/chroot ' \
                  --replace 'CHROOT_CMD="unshare ' 'CHROOT_CMD="${pkgs.util-linux}/bin/unshare ' \
                  --replace /usr/bin/dpkg ${pkgs.dpkg}/bin/dpkg \
                  --replace '#!/bin/sh' '#!/bin/bash' \
                  --subst-var-by VERSION ${prev.debootstrap.version}

                d=$out/share/debootstrap
                mkdir -p $out/{share/debootstrap,bin}

                mv debootstrap $out/bin

                cp -r . $d

                wrapProgram $out/bin/debootstrap \
                  --set PATH ${debootstrapBinPath} \
                  --set-default DEBOOTSTRAP_DIR $d

                mkdir -p $out/man/man8
                mv debootstrap.8 $out/man/man8

                rm -rf $d/debian

                runHook postInstall
            '';
          });
        })
        ];
      };
    in {
      devShells.${system}.default = pkgs.mkShell {
        packages = with pkgs; [
          python312
          vim
          wget
          curl
          gnumake
          git
          qemu_kvm
          gcc
          bc
          flex
          bison
          openssl
          elfutils
          ncurses
          go
          debootstrap
        ];
      };
    };
}

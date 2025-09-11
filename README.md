# KnitFuzz

KnitFuzz is a kernel fuzzing framework that leverages large language models (LLMs) to generate context-aware C programs as seed inputs.

## Appendix

Appendix of the paper is provided as `appendix.pdf`. Please download it instead of reading it on Anonymous Github, as the rendering may be distorted.

## Step

1. Go to call-verifier first to build the docker image.
2. Then go to knitsock to generate seed programs.
3. Finally, go to knitafl to start fuzzing.

## LICENSE

KnitFuzz is licensed under the GNU GPLv3 License during the review process. After the paper is accepted, it will be relicensed using the LICENSE file in corresponding directories.

- `call-verifier` will be relicensed under the MIT License.
- `knitsock` will be relicensed under the Apache License 2.0.
- `knitafl` will be relicensed under the Apache License 2.0.

KnitFuzz contains third party software which is under different license
terms. All such code will be identified clearly using at least one of two
mechanisms:
1. It will be in a separate directory tree with its own `LICENSE.txt` or
   `LICENSE` file at the top containing the specific license and restrictions
   which apply to that software, or
2. It will contain specific license and restriction terms at the top of every
   file.

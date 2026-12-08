# KnitFuzz

KnitFuzz is a kernel fuzzing framework that leverages large language models (LLMs) to generate context-aware C programs as seed inputs.

## Step

1. Go to call-verifier first to build the docker image.
2. Then go to knitsock to generate seed programs.
3. Finally, go to knitafl to start fuzzing.

## Results Artifacts

The sample result is in the `results` directory. The full results is available at the release page of this repository.

The `results` in release page is archived using `squashfs`:

To read the files in results.squashfs, you can mount it to a directory:

```bash
sudo mount -t squashfs -o loop results.squashfs /mnt/results
```

List files (equivalent to `tar -tf or zcat | tar -t`):

```bash
unsquashfs -l results.squashfs
unsquashfs -l results.squashfs /default   # list the default directory
```

Extract a specific file (equivalent to `tar -x <file>`):

```bash
unsquashfs -f -d extracted results.squashfs default-result.csv
```

Extract the entire squashfs archive (without mounting):

```bash
unsquashfs results.squashfs
```

## LICENSE

KnitFuzz is licensed using the LICENSE file in corresponding directories.

- `call-verifier` is licensed under the MIT License.
- `knitsock` is licensed under the Apache License 2.0.
- `knitafl` is licensed under the Apache License 2.0.
- `llvm-similarity` is licensed under the Apache License 2.0.

KnitFuzz contains third party software which is under different license
terms. All such code will be identified clearly using at least one of two
mechanisms:

1. It will be in a separate directory tree with its own `LICENSE.txt` or
   `LICENSE` file at the top containing the specific license and restrictions
   which apply to that software, or
2. It will contain specific license and restriction terms at the top of every
   file.

## Citation

```
@inproceedings{zhang2026knitfuzz,
  author    = {Zhang, Siwei and Hoque, Endadul},
  title     = {KnitFuzz: LLM-guided Kernel Fuzzing via Context-Sensitive Socket System Calls},
  year      = {2026},
  isbn      = {9798400725623},
  publisher = {Association for Computing Machinery},
  address   = {New York, NY, USA},
  url       = {https://doi.org/10.1145/3800506.3803511},
  doi       = {10.1145/3800506.3803511},
  booktitle = {Proceedings of the Sixteenth ACM Conference on Data and Application Security and Privacy},
  pages     = {321–334},
  numpages  = {14},
  keywords  = {kernel security, networking, fuzzing, llm},
  location  = {Frankfurt am Main, Germany},
  series    = {CODASPY '26}
}
```

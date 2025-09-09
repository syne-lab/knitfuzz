# Results

This directory contains results for a single fuzzing run. The whole results dataset will be made public after the paper is accepted.

To view the json log file, you can use the following command:

```bash
jq -r '.code[2].source' results/good/1296.log.json | less
```

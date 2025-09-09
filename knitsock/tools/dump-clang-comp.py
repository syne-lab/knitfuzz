#!/usr/bin/env python3

import json
from optparse import OptionParser


def main():
    parser = OptionParser()
    parser.add_option(
        "-i",
        "--input",
        dest="input",
        help="Input file -- clangd log",
        type="string",
    )
    (options, args) = parser.parse_args()
    if not options.input:
        parser.error("Input file not given")

    dedup = set()

    with open(options.input, "r") as f:
        next_line = False
        target_jsons = []
        for line in f:
            if next_line:
                k = line.find(">>> ")
                if k == -1:
                    raise ValueError("""Please enable clangd verbose logging by adding
{ 
"clangd.arguments": [
        "--log=verbose"
    ]
} to your .vscode/settings.json file.""")
                target_jsons.append(line[k + 4 :])
                next_line = False
            if "--> reply:textDocument/completion" in line:
                next_line = True
    if len(target_jsons) == 0:
        raise ValueError("No completion request found in the log file")
    for target_json in target_jsons:
        target = json.loads(target_json)
        content = []
        for item in target["result"]["items"]:
            content.append('"' + item["insertText"] + '",')
        if '\n'.join(content) in dedup:
            continue
        dedup.add('\n'.join(content))
        dedup_again = []
        for item in content:
            if item in dedup_again:
                continue
            dedup_again.append(item)
            print(item)
        print()


if __name__ == "__main__":
    main()
#!/usr/bin/env python3

import json
import matplotlib.pyplot as plt
import optparse
import glob

import numpy as np


def get_comma_separated_args(option, opt, value, parser):
    setattr(parser.values, option.dest, value.split(","))


def main():
    parser = optparse.OptionParser()
    parser.add_option(
        "-i",
        "--input",
        dest="input",
        help="Input folder",
        type="string",
        action="callback",
        callback=get_comma_separated_args,
    )
    (options, args) = parser.parse_args()
    if not options.input:
        parser.error("Input folders not given")

    for input_dir in options.input:
        actual_reprompt_dict = {
            -1: 0,
            0: 0,
            1: 0,
            2: 0,
            3: 0,
            4: 0,
            5: 0,
            6: 0,
            7: 0,
            8: 0,
            9: 0,
            10: 0,
        }
        input_tokens_dict = {
            -1: 0,
            0: 0,
            1: 0,
            2: 0,
            3: 0,
            4: 0,
            5: 0,
            6: 0,
            7: 0,
            8: 0,
            9: 0,
            10: 0,
        }
        output_tokens_dict = {
            -1: 0,
            0: 0,
            1: 0,
            2: 0,
            3: 0,
            4: 0,
            5: 0,
            6: 0,
            7: 0,
            8: 0,
            9: 0,
            10: 0,
        }

        files = glob.glob(f"{input_dir}/good/*.log.json")
        for file in files:
            with open(file, "r") as f:
                data = json.load(f)
                actual_reprompt: int = data["config"]["actual_reprompt"]
                input_tokens = data["config"]["input_tokens"]
                output_tokens = data["config"]["output_tokens"]
                actual_reprompt_dict[actual_reprompt] += 1
                input_tokens_dict[actual_reprompt] += input_tokens
                output_tokens_dict[actual_reprompt] += output_tokens
        files = glob.glob(f"{input_dir}/bad/*.log.json")
        for file in files:
            with open(file, "r") as f:
                data = json.load(f)
                input_tokens = data["config"]["input_tokens"]
                output_tokens = data["config"]["output_tokens"]
                actual_reprompt_dict[-1] += 1
                input_tokens_dict[-1] += input_tokens
                output_tokens_dict[-1] += output_tokens
        for k in range(1, 11):
            actual_reprompt_dict[k] = actual_reprompt_dict[k] + actual_reprompt_dict[k-1]
            input_tokens_dict[k] = input_tokens_dict[k] + input_tokens_dict[k-1]
            output_tokens_dict[k] = output_tokens_dict[k] + output_tokens_dict[k-1]
        actual_reprompt_dict[-1] = actual_reprompt_dict[10]
        input_tokens_dict[-1] = input_tokens_dict[10] + input_tokens_dict[-1]
        output_tokens_dict[-1] = output_tokens_dict[10] + output_tokens_dict[-1]
        cost = {}
        for k in range(-1, 11):
            input_tokens_dict[k] = (
                input_tokens_dict[k] // actual_reprompt_dict[k]
                if actual_reprompt_dict[k] > 0
                else 0
            )
            output_tokens_dict[k] = (
                output_tokens_dict[k] // actual_reprompt_dict[k]
                if actual_reprompt_dict[k] > 0
                else 0
            )
            cost[k] = input_tokens_dict[k] * 0.150 / 1000 + output_tokens_dict[k] * 0.6 / 1000

            
        print(actual_reprompt_dict)
        print(input_tokens_dict)
        print(output_tokens_dict)
        print(cost)

if __name__ == "__main__":
    main()

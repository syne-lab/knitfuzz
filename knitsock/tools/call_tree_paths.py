#!/usr/bin/env python3

import json
import argparse
import networkx as nx
import random
from random import randint

SEED = 42

def find_conforming_paths(graph, roots, leaves):
    paths = []
    for root in roots :
        for leaf in leaves :
            paths.extend(nx.all_simple_paths(graph, root, leaf))

    return paths


if __name__ == '__main__':
    random.seed(SEED)
    parser = argparse.ArgumentParser(description='State machine path generator')
    parser.add_argument('--in-file', '-f', default='../config/knitsock/common/call_tree.json', type=str, help='Path to state machine file')
    parser.add_argument('--out-file', '-o', required=True,  type=str, help='Path to store generated paths')
    parser.add_argument('--non-conforming', '-n', action='store_true', help='Generate non-conforming paths')
    parser.add_argument('--complexity', '-c', default=1, type=int, choices=range(1,11), help='Complexity of the paths')


    args = parser.parse_args()


    with open(args.in_file) as call_tree_file:
        call_tree_transitions = json.load(call_tree_file)

    graph = nx.DiGraph()

    # Add nodes
    for state in call_tree_transitions:
        graph.add_node(state)

    # Add edges
    for source, targets in call_tree_transitions.items():
        for target in targets:
            if target is not None:
                graph.add_edge(source, target)


    roots = []
    leaves = []
    for node in graph.nodes :
        if graph.in_degree(node) == 0 : # it's a root
            roots.append(node)
        elif graph.out_degree(node) == 0 : # it's a leaf
            leaves.append(node)

    conforming_paths = find_conforming_paths(graph, roots, leaves)
    non_conforming_paths = []
    if args.non_conforming:
        print('Generating non-conforming paths')
        for _ in range(1000):
            path = []
            for i in range(args.complexity):
                path_index = randint(0, len(conforming_paths)-1)
                node_index = randint(0, len(conforming_paths[path_index])-1)
                path.append(conforming_paths[path_index][node_index])
            non_conforming_paths.append(path)
    
    with open(args.out_file, 'w') as out_file:
        json.dump({'conforming': conforming_paths, 'non_conforming': non_conforming_paths}, out_file, indent=4)


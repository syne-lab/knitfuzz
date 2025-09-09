#!/usr/bin/env python3

import graphviz
import json

with open('../config/knitsock/common/call_tree.json') as call_tree_file:
    call_tree_transitions = json.load(call_tree_file)

# Create Digraph object
dot = graphviz.Digraph()

# Add nodes
for state in call_tree_transitions:
    dot.node(state)

# Add edges
for source, targets in call_tree_transitions.items():
    for target in targets:
        if target is not None:
            dot.edge(source, target)  # Corrected transition direction

# Render and save graph
dot.render('call_tree', format='svg', cleanup=True)

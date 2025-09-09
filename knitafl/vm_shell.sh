#!/bin/bash

# Usage: vm_shell.sh <vm_id>
ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectionAttempts=3 -p $((30022 + $1)) -i image/*.id_rsa root@localhost

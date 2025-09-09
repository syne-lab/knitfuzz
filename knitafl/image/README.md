# Root FS

The `create-image.sh` script will create a rootfs for the VM testbed.

```bash
# Compared to the original `create-image.sh`,
# it adds a virtio fstab record.
echo 'workspace /root/workspace 9p trans=virtio,version=9p2000.L 0 0' | sudo tee -a $DIR/etc/fstab
```
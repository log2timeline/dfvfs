#!/usr/bin/env bash
#
# Script to generate dfVFS test files on Linux.

EXIT_SUCCESS=0
EXIT_FAILURE=1

# Checks the availability of a binary and exits if not available.
#
# Arguments:
#   a string containing the name of the binary
#
assert_availability_binary()
{
	local BINARY=$1

	which "${BINARY}" > /dev/null 2>&1
	if test $? -ne ${EXIT_SUCCESS}
	then
		echo "Missing binary: ${BINARY}"
		echo ""

		exit ${EXIT_FAILURE}
	fi
}

# Creates test file entries without a symbolic link.
#
# Arguments:
#   a string containing the mount point
#
create_test_file_entries_without_link()
{
	MOUNT_POINT=$1

	# Create a directory
	mkdir "${MOUNT_POINT}/a_directory"

	cat >"${MOUNT_POINT}/a_directory/a_file" <<EOT
This is a text file.

We should be able to parse it.
EOT

	cat >"${MOUNT_POINT}/passwords.txt" <<EOT
place,user,password
bank,joesmith,superrich
alarm system,-,1234
treasure chest,-,1111
uber secret laire,admin,admin
EOT

	cat >"${MOUNT_POINT}/a_directory/another_file" <<EOT
This is another file.
EOT
}

# Creates test file entries.
#
# Arguments:
#   a string containing the mount point
#
create_test_file_entries()
{
	MOUNT_POINT=$1

	create_test_file_entries_without_link "${MOUNT_POINT}"

	(cd "${MOUNT_POINT}" && ln -s a_directory/another_file a_link)
}

# Creates test file entries with an extended attributes.
#
# Arguments:
#   a string containing the mount point
#
create_test_file_entries_with_extended_attributes()
{
	MOUNT_POINT=$1

	create_test_file_entries "${MOUNT_POINT}"

	setfattr -n "user.myxattr" -v "My extended attribute" "${MOUNT_POINT}/a_directory/a_file"
}

assert_availability_binary 7z
assert_availability_binary cryptsetup
assert_availability_binary dd
assert_availability_binary debugfs
assert_availability_binary ewfacquire
assert_availability_binary fdisk
assert_availability_binary genisoimage
assert_availability_binary gdisk
assert_availability_binary hformat
assert_availability_binary losetup
assert_availability_binary lvcreate
assert_availability_binary mke2fs
assert_availability_binary mkfs.fat
assert_availability_binary mkfs.xfs
assert_availability_binary mkntfs
assert_availability_binary pvcreate
assert_availability_binary qemu-img
assert_availability_binary qemu-io
assert_availability_binary setfattr
assert_availability_binary vgchange
assert_availability_binary vgcreate
assert_availability_binary zip

CURRENT_GID=$( id -g )
CURRENT_UID=$( id -u )

set -e

mkdir -p test_data

MOUNT_POINT="/mnt/dfvfs"

IMAGE_SIZE=$(( 4 * 1024 * 1024 ))
SECTOR_SIZE=512

sudo mkdir -p "${MOUNT_POINT}"

# Create test image with an EXT2 file system
IMAGE_FILE="test_data/ext2.raw"

dd if=/dev/zero of="${IMAGE_FILE}" bs=${SECTOR_SIZE} count=$(( IMAGE_SIZE / SECTOR_SIZE )) 2> /dev/null

mke2fs -q -t ext2 -L "ext2_test" ${IMAGE_FILE}

sudo mount -o loop,rw "${IMAGE_FILE}" "${MOUNT_POINT}"

sudo chown "${USERNAME}" "${MOUNT_POINT}"

create_test_file_entries_with_extended_attributes "${MOUNT_POINT}"

sudo umount "${MOUNT_POINT}"

# Create test image with an EXT4 file system with creation time and high-precision date and time values
IMAGE_FILE="test_data/ext4.raw"

dd if=/dev/zero of="${IMAGE_FILE}" bs=${SECTOR_SIZE} count=$(( IMAGE_SIZE / SECTOR_SIZE )) 2> /dev/null

mke2fs -q -t ext4 -I 256 -L "ext4_test" ${IMAGE_FILE}

sudo mount -o loop,rw "${IMAGE_FILE}" "${MOUNT_POINT}"

sudo chown "${USERNAME}" "${MOUNT_POINT}"

create_test_file_entries_with_extended_attributes "${MOUNT_POINT}"

sudo umount "${MOUNT_POINT}"

# Create test image with a FAT-12 file system
IMAGE_FILE="test_data/fat12.raw"

dd if=/dev/zero of="${IMAGE_FILE}" bs=${SECTOR_SIZE} count=$(( IMAGE_SIZE / SECTOR_SIZE )) 2> /dev/null

mkfs.fat -F 12 -n "FAT12_TEST" -S ${SECTOR_SIZE} ${IMAGE_FILE}

sudo mount -o loop,rw,gid="${CURRENT_GID}",uid="${CURRENT_UID}" "${IMAGE_FILE}" "${MOUNT_POINT}"

create_test_file_entries_without_link "${MOUNT_POINT}"

sudo umount "${MOUNT_POINT}"

# Create test image with a NTFS file system
IMAGE_FILE="test_data/ntfs.raw"

dd if=/dev/zero of="${IMAGE_FILE}" bs=${SECTOR_SIZE} count=$(( IMAGE_SIZE / SECTOR_SIZE )) 2> /dev/null

mkntfs -F -q -L "ntfs_test" -s ${SECTOR_SIZE} ${IMAGE_FILE}

sudo mount -o loop,rw "${IMAGE_FILE}" "${MOUNT_POINT}"

create_test_file_entries "${MOUNT_POINT}"

sudo umount "${MOUNT_POINT}"

# Create test image with a NTFS file system with short (8.3) names
IMAGE_FILE="test_data/ntfs-short_names.raw"

dd if=/dev/zero of="${IMAGE_FILE}" bs=${SECTOR_SIZE} count=$(( IMAGE_SIZE / SECTOR_SIZE )) 2> /dev/null

mkntfs -F -q -L "ntfs_test" -s ${SECTOR_SIZE} ${IMAGE_FILE}

sudo mount -t ntfs-3g -o loop,rw "${IMAGE_FILE}" "${MOUNT_POINT}"

create_test_file_entries "${MOUNT_POINT}"

# Note that ntfs-3g only allows a short name to be set on a file entry without hard links.
setfattr -n "system.ntfs_dos_name" -v "A_DIRE~1" "${MOUNT_POINT}/a_directory"
# typos:ignore
setfattr -n "system.ntfs_dos_name" -v "ANOTHE~1" "${MOUNT_POINT}/a_directory/another_file"
setfattr -n "system.ntfs_dos_name" -v "PASSWO~1.TXT" "${MOUNT_POINT}/passwords.txt"

ln "${MOUNT_POINT}/passwords.txt" "${MOUNT_POINT}/a_hard_link"

sudo umount "${MOUNT_POINT}"

# Create test image with a NTFS file system with an object identifier
IMAGE_FILE="test_data/ntfs_object_id.raw"

dd if=/dev/zero of="${IMAGE_FILE}" bs=${SECTOR_SIZE} count=$(( IMAGE_SIZE / SECTOR_SIZE )) 2> /dev/null

mkntfs -F -q -L "ntfs_test" -s ${SECTOR_SIZE} ${IMAGE_FILE}

sudo mount -o loop,rw "${IMAGE_FILE}" "${MOUNT_POINT}"

create_test_file_entries "${MOUNT_POINT}"

# Note that ntfs-3g expects the object identifier as a little-endian GUID.
setfattr -n "system.ntfs_object_id" -v 0xa5b1d07a381df34b9c8e5f3a2b6c1e01 "${MOUNT_POINT}/a_directory/a_file"

sudo umount "${MOUNT_POINT}"

# Create test image with an XFS file system
IMAGE_SIZE=$(( 16 * 1024 * 1024 ))
IMAGE_FILE="test_data/xfs.raw"

dd if=/dev/zero of="${IMAGE_FILE}" bs=${SECTOR_SIZE} count=$(( IMAGE_SIZE / SECTOR_SIZE )) 2> /dev/null

# Note that these environment variables are necessary to allow for a XFS v5 file system < 300 MiB.
export TEST_DEV=1
export TEST_DIR=1
export QA_CHECK_FS=1

mkfs.xfs -q -L "xfs_test" ${IMAGE_FILE}

export TEST_DEV=
export TEST_DIR=
export QA_CHECK_FS=

sudo mount -o loop,rw "${IMAGE_FILE}" "${MOUNT_POINT}"

sudo chown "${USERNAME}" "${MOUNT_POINT}"

create_test_file_entries_with_extended_attributes "${MOUNT_POINT}"

sudo umount "${MOUNT_POINT}"

# Create test split RAW image with an ext2 file system
IMAGE_SIZE=$(( 4 * 1024 * 1024 ))
SPLIT_SIZE=$(( IMAGE_SIZE / 2 ))

dd if="test_data/ext2.raw" of="test_data/ext2.splitraw.000" bs=${SECTOR_SIZE} count=$(( SPLIT_SIZE / SECTOR_SIZE )) 2> /dev/null
dd if="test_data/ext2.raw" of="test_data/ext2.splitraw.001" bs=${SECTOR_SIZE} skip=$(( SPLIT_SIZE / SECTOR_SIZE )) 2> /dev/null

# Create test E01 image with an ext2 file system
ewfacquire -u -c best -C case -D description -e examiner -E evidence -M logical -N notes -t test_data/ext2 test_data/ext2.raw

# Create test split E01 image with an ext2 file system
ewfacquire -u -c none -C case -D description -e examiner -E evidence -M logical -N notes -S 3145728 -t test_data/ext2.split test_data/ext2.raw

# TODO: Create test Ex01 image with an ext2 file system

# Create test QCOW2 image with an ext2 file system
qemu-img convert -f raw -O qcow2 test_data/ext2.raw test_data/ext2.qcow2

# TODO: Create test VDI image with an ext2 file system

# Create test VHD image with an ext2 file system
qemu-img convert -f raw -O vpc test_data/ext2.raw test_data/ext2.vhd

# Create test VHDX image with an ext2 file system
qemu-img convert -f raw -O vhdx test_data/ext2.raw test_data/ext2.vhdx

# Create test VMDK image with an ext2 file system
qemu-img convert -f raw -O vmdk test_data/ext2.raw test_data/ext2.vmdk

# Create test differential VMDK image with test_data/ext2.vmdk as parent image
# and an additional file /a_directory/new_file.
(
	cd test_data || exit ${EXIT_FAILURE}

	qemu-img create -f vmdk -o subformat=monolithicSparse -b ext2.vmdk -F vmdk ext2-differential.vmdk

	cp ext2.raw .tmp_ext2-differential.raw
	echo "This is a file in the differential image." > .tmp_new_file
	debugfs -w -f - .tmp_ext2-differential.raw <<EOT
cd a_directory
write .tmp_new_file new_file
EOT

	# Write the 64 KiB grains that differ from the parent image.
	for GRAIN in $(cmp -l ext2.raw .tmp_ext2-differential.raw | awk '{ print int(($1 - 1) / 65536) }' | uniq)
	do
		dd if=.tmp_ext2-differential.raw of=.tmp_grain bs=64k skip="${GRAIN}" count=1 2> /dev/null
		qemu-io -f vmdk -c "write -s .tmp_grain $(( GRAIN * 65536 )) 65536" ext2-differential.vmdk
	done

	qemu-img compare ext2-differential.vmdk .tmp_ext2-differential.raw

	rm -f .tmp_ext2-differential.raw .tmp_grain .tmp_new_file
)

# Create test image with a MBR partition table with 2 partitions one with an ext2 file system and the other with ext4
IMAGE_FILE="test_data/mbr.raw"

dd if=/dev/zero of="${IMAGE_FILE}" bs=${SECTOR_SIZE} count=$(( IMAGE_SIZE / SECTOR_SIZE )) 2> /dev/null

fdisk -b ${SECTOR_SIZE} -u "${IMAGE_FILE}" <<EOT
n
p
1

+64K

n
e
2


n

+64K
w
EOT

sudo losetup -o $(( 1 * SECTOR_SIZE )) --sizelimit $(( 129 * SECTOR_SIZE )) /dev/loop99 ${IMAGE_FILE}

sudo mke2fs -q -t ext3 -L "ext3_test" -O "^has_journal" /dev/loop99

sudo mount -o loop,rw /dev/loop99 "${MOUNT_POINT}"

sudo chown "${USERNAME}" "${MOUNT_POINT}"

create_test_file_entries_with_extended_attributes "${MOUNT_POINT}"

sudo umount "${MOUNT_POINT}"

sudo losetup -d /dev/loop99

sudo losetup -o $(( 131 * SECTOR_SIZE )) --sizelimit $(( 129 * SECTOR_SIZE )) /dev/loop99 ${IMAGE_FILE}

sudo mke2fs -q -t ext4 -L "ext4_test"  -O "^has_journal" /dev/loop99

sudo mount -o loop,rw /dev/loop99 "${MOUNT_POINT}"

sudo chown "${USERNAME}" "${MOUNT_POINT}"

create_test_file_entries_with_extended_attributes "${MOUNT_POINT}"

sudo umount "${MOUNT_POINT}"

sudo losetup -d /dev/loop99

# Create test image with a GPT partition table with 2 partitions with an ext3
# file system in the first partition and an ext4 file system in the second
# partition.
IMAGE_FILE="test_data/gpt.raw"

dd if=/dev/zero of="${IMAGE_FILE}" bs=${SECTOR_SIZE} count=$(( IMAGE_SIZE / SECTOR_SIZE )) 2> /dev/null

gdisk "${IMAGE_FILE}" <<EOT
n
1

+64K
8300
n
2

+64K
8300
w
y
EOT

sudo losetup -o $(( 2048 * SECTOR_SIZE )) --sizelimit $(( 128 * SECTOR_SIZE )) /dev/loop99 ${IMAGE_FILE}

sudo mke2fs -q -t ext3 -L "ext3_test" -O "^has_journal" /dev/loop99

sudo mount -o loop,rw /dev/loop99 "${MOUNT_POINT}"

sudo chown "${USERNAME}" "${MOUNT_POINT}"

create_test_file_entries_with_extended_attributes "${MOUNT_POINT}"

sudo umount "${MOUNT_POINT}"

sudo losetup -d /dev/loop99

sudo losetup -o $(( 4096 * SECTOR_SIZE )) --sizelimit $(( 128 * SECTOR_SIZE )) /dev/loop99 ${IMAGE_FILE}

sudo mke2fs -q -t ext4 -L "ext4_test"  -O "^has_journal" /dev/loop99

sudo mount -o loop,rw /dev/loop99 "${MOUNT_POINT}"

sudo chown "${USERNAME}" "${MOUNT_POINT}"

create_test_file_entries_with_extended_attributes "${MOUNT_POINT}"

sudo umount "${MOUNT_POINT}"

sudo losetup -d /dev/loop99

# Create test image with a GPT partition table with 2 partitions with an ext3
# file system in the first partition and an ext4 file system in the third
# partition.
IMAGE_FILE="test_data/gpt_non_sequential.raw"

dd if=/dev/zero of="${IMAGE_FILE}" bs=${SECTOR_SIZE} count=$(( IMAGE_SIZE / SECTOR_SIZE )) 2> /dev/null

gdisk "${IMAGE_FILE}" <<EOT
n
1

+64K
8300
n
2

+64K
8300
n
3

+64K
8300
d
2
w
y
EOT

sudo losetup -o $(( 2048 * SECTOR_SIZE )) --sizelimit $(( 128 * SECTOR_SIZE )) /dev/loop99 ${IMAGE_FILE}

sudo mke2fs -q -t ext3 -L "ext3_test" -O "^has_journal" /dev/loop99

sudo mount -o loop,rw /dev/loop99 "${MOUNT_POINT}"

sudo chown "${USERNAME}" "${MOUNT_POINT}"

create_test_file_entries_with_extended_attributes "${MOUNT_POINT}"

sudo umount "${MOUNT_POINT}"

sudo losetup -d /dev/loop99

sudo losetup -o $(( 6144 * SECTOR_SIZE )) --sizelimit $(( 128 * SECTOR_SIZE )) /dev/loop99 ${IMAGE_FILE}

sudo mke2fs -q -t ext4 -L "ext4_test"  -O "^has_journal" /dev/loop99

sudo mount -o loop,rw /dev/loop99 "${MOUNT_POINT}"

sudo chown "${USERNAME}" "${MOUNT_POINT}"

create_test_file_entries_with_extended_attributes "${MOUNT_POINT}"

sudo umount "${MOUNT_POINT}"

sudo losetup -d /dev/loop99

# Create test image with an empty GPT partition table with 1 MBR partition with an ext3
# file system.
IMAGE_FILE="test_data/gpt_empty_with_mbr.raw"

dd if=/dev/zero of="${IMAGE_FILE}" bs=${SECTOR_SIZE} count=$(( IMAGE_SIZE / SECTOR_SIZE )) 2> /dev/null

gdisk "${IMAGE_FILE}" <<EOT
o
y
w
y
EOT

# Note that fdisk will write into the GPT partition entries area if the partition start offset
# is not set correctly.
fdisk -u "${IMAGE_FILE}" <<EOT
M
d
n
p
1
48
+128K
w
EOT

sudo losetup -o $(( 48 * SECTOR_SIZE )) --sizelimit $(( 256 * SECTOR_SIZE )) /dev/loop99 ${IMAGE_FILE}

sudo mke2fs -q -t ext3 -L "ext3_test" -O "^has_journal" /dev/loop99

sudo mount -o loop,rw /dev/loop99 "${MOUNT_POINT}"

sudo chown "${USERNAME}" "${MOUNT_POINT}"

create_test_file_entries_with_extended_attributes "${MOUNT_POINT}"

sudo umount "${MOUNT_POINT}"

sudo losetup -d /dev/loop99

# Create test image with an empty GPT partition table and no MBR partitions.
IMAGE_FILE="test_data/gpt_empty.raw"

dd if=/dev/zero of="${IMAGE_FILE}" bs=${SECTOR_SIZE} count=$(( IMAGE_SIZE / SECTOR_SIZE )) 2> /dev/null

gdisk "${IMAGE_FILE}" <<EOT
o
y
w
y
EOT

# Note that only the MBR partition table entries are zeroed, the MBR signature
# is kept. This has the image scanned as a GPT and not as an MBR with
# partitions.
dd if=/dev/zero of="${IMAGE_FILE}" bs=1 seek=446 count=64 conv=notrunc 2> /dev/null

# Create test image with an MBR partition table with a partition that
# contains a GPT with one partition.
IMAGE_FILE="test_data/gpt_in_mbr.raw"

dd if=/dev/zero of="${IMAGE_FILE}" bs=${SECTOR_SIZE} count=16384 2> /dev/null

sfdisk "${IMAGE_FILE}" <<EOT
label: dos
start=128,size=8192,type=83
EOT

TMP_IMAGE_FILE=".tmp_gpt_in_mbr_part.raw"
dd if=/dev/zero of="${TMP_IMAGE_FILE}" bs=${SECTOR_SIZE} count=8192 2> /dev/null

gdisk "${TMP_IMAGE_FILE}" <<EOT
n
1

+64K
8300
w
y
EOT

dd if="${TMP_IMAGE_FILE}" of="${IMAGE_FILE}" bs=${SECTOR_SIZE} seek=128 count=8192 conv=notrunc 2> /dev/null
rm "${TMP_IMAGE_FILE}"

# Create test image with an MBR partition table with a partition that
# contains an empty GPT.
IMAGE_FILE="test_data/gpt_empty_in_mbr.raw"

dd if=/dev/zero of="${IMAGE_FILE}" bs=${SECTOR_SIZE} count=16384 2> /dev/null

sfdisk "${IMAGE_FILE}" <<EOT
label: dos
start=128,size=8192,type=83
EOT

dd if="test_data/gpt_empty.raw" of="${IMAGE_FILE}" bs=${SECTOR_SIZE} seek=128 count=8192 conv=notrunc 2> /dev/null

# Create test image with an MBR partition table with a partition that
# contains a UFS1 volume with a BSD disklabel.
IMAGE_FILE="test_data/ufs1_in_mbr.raw"

dd if=/dev/zero of="${IMAGE_FILE}" bs=${SECTOR_SIZE} count=16384 2> /dev/null

sfdisk "${IMAGE_FILE}" <<EOT
label: dos
start=128,size=8192,type=83
EOT

dd if="test_data/ufs1.raw" of="${IMAGE_FILE}" bs=${SECTOR_SIZE} seek=128 count=8192 conv=notrunc 2> /dev/null

# Create test image with a LVM with 2 volumes with an EXT2 file system in the
# first volume.
IMAGE_SIZE=$(( 10 * 1024 * 1024 ))

IMAGE_FILE="test_data/lvm.raw"

dd if=/dev/zero of="${IMAGE_FILE}" bs=${SECTOR_SIZE} count=$(( IMAGE_SIZE / SECTOR_SIZE )) 2> /dev/null

sudo losetup /dev/loop99 ${IMAGE_FILE}

sudo pvcreate -q /dev/loop99 2>&1 | sed '/is using an old PV header, modify the VG to update/ d;/open failed: No medium found/ d'

sudo vgcreate -q test_volume_group /dev/loop99 2>&1 | sed '/is using an old PV header, modify the VG to update/ d;/open failed: No medium found/ d'

sudo lvcreate -q --name test_logical_volume1 --size 4m --type linear test_volume_group 2>&1 | sed '/is using an old PV header, modify the VG to update/ d;/open failed: No medium found/ d'

sudo mke2fs -q -t ext2 -L "ext2_test" /dev/test_volume_group/test_logical_volume1

sudo mount -o loop,rw /dev/test_volume_group/test_logical_volume1 "${MOUNT_POINT}"

sudo chown "${USERNAME}" "${MOUNT_POINT}"

create_test_file_entries_with_extended_attributes "${MOUNT_POINT}"

sudo umount "${MOUNT_POINT}"

sudo lvcreate -q --name test_logical_volume2 --size 4m --type linear test_volume_group 2>&1 | sed '/is using an old PV header, modify the VG to update/ d;/open failed: No medium found/ d'

sudo vgchange -q --activate n test_volume_group 2>&1 | sed '/is using an old PV header, modify the VG to update/ d;/open failed: No medium found/ d'

sudo losetup -d /dev/loop99

# Create test image with a LUKS 1 and an EXT2 file system
IMAGE_FILE="test_data/luks1.raw"

dd if=/dev/zero of="${IMAGE_FILE}" bs=${SECTOR_SIZE} count=$(( IMAGE_SIZE / SECTOR_SIZE )) 2> /dev/null

cryptsetup --batch-mode --cipher aes-cbc-plain --hash sha1 --type luks1 luksFormat "${IMAGE_FILE}" <<EOT
luksde-TEST
EOT

sudo cryptsetup luksOpen "${IMAGE_FILE}" dfvfs_luks <<EOT
luksde-TEST
EOT

sudo mke2fs -q -t ext2 -L "ext2_test" /dev/mapper/dfvfs_luks

sudo mount -o loop,rw /dev/mapper/dfvfs_luks "${MOUNT_POINT}"

sudo chown "${USERNAME}" "${MOUNT_POINT}"

create_test_file_entries_with_extended_attributes "${MOUNT_POINT}"

sudo umount "${MOUNT_POINT}"

sleep 1

sudo cryptsetup luksClose dfvfs_luks

# Create test image with a LUKS 2 and an EXT2 file system
IMAGE_SIZE=$(( 4096 * 1024 ))

IMAGE_FILE="test_data/luks2.raw"

dd if=/dev/zero of="${IMAGE_FILE}" bs=${SECTOR_SIZE} count=$(( IMAGE_SIZE / SECTOR_SIZE )) 2> /dev/null

cryptsetup --batch-mode --cipher aes-cbc-plain --hash sha1 --type luks2 luksFormat "${IMAGE_FILE}" <<EOT
luksde-TEST
EOT

# TODO: fix allow for "Requested offset is beyond real size of device"
# sudo cryptsetup luksOpen "${IMAGE_FILE}" dfvfs_luks <<EOT
# luksde-TEST
# EOT

# sudo mke2fs -q -t ext2 -L "ext2_test" /dev/mapper/dfvfs_luks

# sudo mount -o loop,rw /dev/mapper/dfvfs_luks "${MOUNT_POINT}"

# sudo chown "${USERNAME}" "${MOUNT_POINT}"

# create_test_file_entries_with_extended_attributes "${MOUNT_POINT}"

# sudo umount "${MOUNT_POINT}"

# sleep 1

# sudo cryptsetup luksClose dfvfs_luks

# Create test image with a (traditional) HFS file system
IMAGE_FILE="test_data/hfs.raw"

dd if=/dev/zero of="${IMAGE_FILE}" bs=${SECTOR_SIZE} count=$(( IMAGE_SIZE / SECTOR_SIZE )) 2> /dev/null

hformat -f -l "hfs_test" "${IMAGE_FILE}" 0

sudo mount -o loop,rw,gid="${CURRENT_GID}",uid="${CURRENT_UID}" "${IMAGE_FILE}" "${MOUNT_POINT}"

sudo chown "${USERNAME}" "${MOUNT_POINT}"

create_test_file_entries_without_link "${MOUNT_POINT}"

sudo umount "${MOUNT_POINT}"

# Create test image with ISO9660 level 3 file system
sudo mount -o loop,rw test_data/ext2.raw "${MOUNT_POINT}"

genisoimage -input-charset utf8 -iso-level 3 -o test_data/iso9660.raw "${MOUNT_POINT}"

sudo umount "${MOUNT_POINT}"

# Create test ZIP file with a Deflate64 compressed entry
(cd test_data && 7z a -tzip -mm=Deflate64 zip/syslog_deflate64.zip syslog)

# Create test ZIP file with a ZipCrypto encrypted entry
(cd test_data && zip -P dfvfs zip/syslog_zipcrypto.zip syslog)

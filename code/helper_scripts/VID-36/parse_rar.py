import struct, sys

d = open(sys.argv[1], "rb").read()
print("size", len(d), d[:8])
pos = 7
while pos < len(d) - 8:
    crc, = struct.unpack_from("<H", d, pos)
    htype = d[pos+2]
    fl, = struct.unpack_from("<H", d, pos+3)
    hsize, = struct.unpack_from("<H", d, pos+5)
    p = pos + 7
    if fl and 0x8000:
        add, = struct.unpack_from("<I", d, p)
        p += 4
    if htype == 0x74:
        pack, = struct.unpack_from("<I", d, p)
        unp, = struct.unpack_from("<I", d, p+4)
        host = d[p+8]
        fcrс, = struct.unpack_from("<I", d, p+9)
        unpver = d[p+17]
        method = d[p+18]
        nsize, = struct.unpack_from("<H", d, p+19)
        name = d[p+23:p+23+nsize].split(b"\x00")[0].decode("utf8", "replace")
        data_off = pos + hsize
        print("FILE flags=0x%04x method=0x%02x pack=%d unp=%d host=%d name=%s data_off=%d"
              % (fl, method, pack, unp, host, name, data_off))
        pos = data_off + pack
    elif htype == 0x7b:
        print("ENDARC"); break
    else:
        print("hdr type=0x%02x flags=0x%04x hsize=%d at %d" % (htype, fl, hsize, pos))
        pos = pos + hsize

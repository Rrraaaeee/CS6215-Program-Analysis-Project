# SVF and compiler padding (Listing 4)

`padded.c` is the dispatch-table program: `struct fmt { int id; fn *decode; }` needs four bytes
of padding, and clang writes the initialiser of `formats` with the padding as a member of its
own. `nopad.c` differs only in `long id`, which needs no padding.

    clang -c -emit-llvm -g -O0 -Xclang -disable-O0-optnone -fno-discard-value-names -w padded.c -o padded.bc
    wpa -ander -print-fp -stat=false padded.bc        # "!!!has no targets!!!"
    wpa -ander -print-fp -stat=false nopad.bc         # bmp_decode, jpg_decode
    wpa -ander -print-fp -stat=false -field-limit=0 padded.bc   # both (field-insensitive)

`wpa` is SVF 3.4 (`tools/svf-venv/lib/python*/site-packages/pysvf/SVF/Release-build/bin/wpa`).

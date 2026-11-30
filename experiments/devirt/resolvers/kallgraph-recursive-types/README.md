# KallGraph and mutually recursive types (Listing 5)

`recursive.c` reproduces JasPer's box records: the box type holds a pointer to the operation
record and the record's functions take a box. With clang 14, the record type gets a `{}*`
placeholder member and the table initialiser an unnamed struct type. `not_recursive.c` differs
only in that the functions take `void *`.

    python3 nsa/devirt/run_kallgraph.py --src <dir> --out <out> --cflags "" <dir>

(one program per directory). KallGraph names no target for `recursive.c` and all three targets
for `not_recursive.c` (`<out>/kallgraph-sites.json`).

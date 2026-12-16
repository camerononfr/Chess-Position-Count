"""V-J Part A.3: compare `cprgen features` with the Node reference features.mjs, all columns, line by line.

    python -I a3_compare_features.py <native.tsv> <node.tsv> <label>   (appends a summary to stdout)
"""
import sys, hashlib, collections

nat_path, node_path, label = sys.argv[1:4]
nb = open(nat_path, 'rb').read()
db = open(node_path, 'rb').read()
nat = nb.decode().replace('\r\n', '\n').rstrip('\n').split('\n')
node = db.decode().replace('\r\n', '\n').rstrip('\n').split('\n')
print(f'[{label}] native {len(nat)} lines (CRLF {b"\r\n" in nb}), node {len(node)} lines (CRLF {b"\r\n" in db})')
print(f'[{label}] header equal: {nat[0] == node[0]}; columns {len(nat[0].split(chr(9)))}')
diff_rows = 0
diff_cols = collections.Counter()
examples = []
for i, (a, b) in enumerate(zip(nat[1:], node[1:])):
    if a != b:
        diff_rows += 1
        ca, cb = a.split('\t'), b.split('\t')
        for k, (x, y) in enumerate(zip(ca, cb)):
            if x != y:
                diff_cols[nat[0].split('\t')[k]] += 1
        if len(examples) < 5:
            examples.append((i, a, b))
print(f'[{label}] rows compared {min(len(nat), len(node)) - 1}; rows differing {diff_rows}; by column {dict(diff_cols)}')
for e in examples:
    print(f'   row {e[0]}:\n     native {e[1]}\n     node   {e[2]}')
norm_n = ('\n'.join(nat) + '\n').encode()
norm_d = ('\n'.join(node) + '\n').encode()
print(f'[{label}] SHA-256 (LF-normalised) native {hashlib.sha256(norm_n).hexdigest()[:16]}, node {hashlib.sha256(norm_d).hexdigest()[:16]}; '
      f'byte-identical after LF normalisation: {norm_n == norm_d}')
# column sums (shares of each rule on this sample)
hdr = nat[0].split('\t')
sums = collections.Counter()
for row in nat[1:]:
    c = row.split('\t')
    for k in range(3, len(c)):
        if c[k] == '1':
            sums[hdr[k]] += 1
print(f'[{label}] count of 1s per column (native): {dict(sums)}')

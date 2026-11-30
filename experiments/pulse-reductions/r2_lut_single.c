/* Same as r1, but the loop bound is a single field. */
struct lut { unsigned char *buf; int chans; int ents; };
int put(int c);
int lut_output_single(struct lut *l) {
  int i, n;
  l->buf = 0;
  n = l->ents;
  for (i = 0; i < n; ++i)
    if (put(l->buf[i])) return -1;
  return 0;
}

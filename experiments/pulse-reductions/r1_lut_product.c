/* Reduction of jas_icclut8_output: a field is set to NULL, then indexed in a
   loop whose bound is the product of two other fields. */
struct lut { unsigned char *buf; int chans; int ents; };
int put(int c);
int lut_output_product(struct lut *l) {
  int i, n;
  l->buf = 0;
  n = l->chans * l->ents;
  for (i = 0; i < n; ++i)
    if (put(l->buf[i])) return -1;
  return 0;
}

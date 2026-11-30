/* r1 preceded by the output calls and the 3x3 loop that come before the
   dereference in jas_icclut8_output. */
struct lut { unsigned char *buf; int chans; int ents; int e[3][3]; int a, b, c; };
int put(int c);
int put32(int c);
int lut_output_prefix(struct lut *l) {
  int i, j, n;
  l->buf = 0;
  if (put(l->a) == -1 || put(l->b) == -1 || put(l->c) == -1 || put(0) == -1)
    goto error;
  for (i = 0; i < 3; ++i)
    for (j = 0; j < 3; ++j)
      if (put32(l->e[i][j])) goto error;
  if (put32(l->chans) || put32(l->ents)) goto error;
  n = l->chans * l->ents;
  for (i = 0; i < n; ++i)
    if (put(l->buf[i])) goto error;
  return 0;
error:
  return -1;
}

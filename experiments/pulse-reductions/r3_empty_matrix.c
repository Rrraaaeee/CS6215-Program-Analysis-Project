/* Reduction of jas_matrix_create + jpc_tsfb_synthesize: an empty matrix has a
   NULL row table, and a consumer reads row 0 without checking the size. */
#include <stdlib.h>
struct matrix { int numrows; int numcols; int **rows; int *data; };
struct matrix *matrix_create(int numrows, int numcols) {
  struct matrix *m = malloc(sizeof *m);
  int i;
  if (!m) return 0;
  m->numrows = numrows; m->numcols = numcols; m->rows = 0; m->data = 0;
  if (numrows > 0 && !(m->rows = malloc(numrows * sizeof(int *)))) { free(m); return 0; }
  if (numrows * numcols > 0 && !(m->data = malloc(numrows * numcols * sizeof(int)))) { free(m->rows); free(m); return 0; }
  for (i = 0; i < numrows; ++i) m->rows[i] = &m->data[i * numcols];
  return m;
}
int work(int *p, int w, int h);
/* consumer with the size coming from the caller */
int synthesize(struct matrix *a, int numlvls) {
  return numlvls > 0 ? work(&a->rows[0][0], a->numcols, a->numrows) : 0;
}
/* caller that passes sizes read from input */
int read_int(void);
int decode_tile(void) {
  struct matrix *m = matrix_create(read_int(), read_int());
  if (!m) return -1;
  return synthesize(m, 1);
}
/* caller that passes a constant empty size */
int decode_tile_const(void) {
  struct matrix *m = matrix_create(0, 8);
  if (!m) return -1;
  return synthesize(m, 1);
}

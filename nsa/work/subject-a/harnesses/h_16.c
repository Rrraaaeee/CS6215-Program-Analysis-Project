/* Candidate 16: no bridging needed; the unchecked jas_alloc2 (jas_seq.c:223) and the rows_[i] store
 * (jas_seq.c:225) are both inside jas_matrix_bindsub. */
#include "jasper/jasper.h"

void harness_16(jas_matrix_t *mat0, jas_matrix_t *mat1, int r0, int c0, int r1, int c1)
{
	jas_matrix_bindsub(mat0, mat1, r0, c0, r1, c1);
}

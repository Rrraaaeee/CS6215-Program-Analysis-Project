/* Candidate 17: no bridging needed; the unchecked jas_matrix_create (jas_seq.c:183) and the
 * jas_matrix_getref(y, i, j) store (jas_seq.c:186) are both inside jas_matrix_copy. */
#include "jasper/jasper.h"

jas_matrix_t *harness_17(jas_matrix_t *x)
{
	return jas_matrix_copy(x);
}

/* Candidate 2: no bridging needed for source/sink (both inside jas_icclut8_output); the harness replaces the
 * indirect call (*attrval->ops->output)(attrval, out) in jas_iccprof_save (jas_icc.c:426) by a direct call.
 * jas_icc.c is included because jas_icclut8_output is static. */
#include "jas_icc.c"

int harness_2(jas_iccattrval_t *attrval, jas_stream_t *out)
{
	return jas_icclut8_output(attrval, out);
}

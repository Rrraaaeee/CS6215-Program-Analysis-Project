/* Candidate 18: no bridging needed; the unchecked jpc_cod_gettsfb (jpc_enc.c:991) and jpc_tsfb_getbands
 * (jpc_enc.c:992) are both inside jpc_enc_encodemainhdr. jpc_enc.c included: the function is static. */
#include "jpc_enc.c"

int harness_18(jpc_enc_t *enc)
{
	return jpc_enc_encodemainhdr(enc);
}

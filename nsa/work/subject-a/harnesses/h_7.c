/* Candidate 7: replaces the marker-table dispatch (*mstabent->action)(dec, ms) in jpc_dec_decode by direct
 * calls jpc_dec_process_siz -> jpc_dec_process_eoc (which calls jpc_dec_tilefini for every tile); the
 * return-value check of jpc_dec_decode (jpc_dec.c:399-403) is kept. jpc_dec.c included: functions are static. */
#include "jpc_dec.c"

int harness_7(jpc_dec_t *dec, jpc_ms_t *sizms, jpc_ms_t *eocms)
{
	int ret;
	ret = jpc_dec_process_siz(dec, sizms);
	if (ret < 0) {
		return -1;
	} else if (ret > 0) {
		return 0;
	}
	return jpc_dec_process_eoc(dec, eocms);
}

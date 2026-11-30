# Coverage of the blind NULL-dereference audit (scoped run)

Method: source reading and text search only. Nothing was built or executed, no
analyzers, no web, no git, no sub-agents. Only files under the `src` tree and the
brief were read. Findings are in `findings.json` (63 entries).

The 15 scoped files total about 51,000 lines. The eight smaller files were read
in full (or nearly). The seven largest could not be read line by line within the
budget and were covered by targeted pattern searches plus reading of the regions
those searches pointed at. That difference matters for how much weight an absence
of findings should carry, so it is spelled out per file below.

## Examined in depth (read in full)

| File | Lines | Notes |
|---|---|---|
| `src/isomedia/media_odf.c` | 529 | every function read |
| `src/isomedia/track.c` | 1644 | every function read |
| `src/isomedia/drm_sample.c` | 1894 | every function read (including `#if 0` blocks, not reported) |
| `src/odf/odf_codec.c` | 736 | every function read |
| `src/scenegraph/commands.c` | 998 | every function read; callee NULL handling checked for the main scenegraph helpers |
| `src/filters/reframe_latm.c` | 677 | all code read; filter registration tables at the end skipped |
| `src/filters/reframe_mpgvid.c` | 1213 | lines 100-1110 read (configure, duration check, dispatch, process, probe); first ~100 lines (struct) and registration tables skimmed |
| `src/media_tools/isom_hinter.c` | 1307 | every function read |

## Partly read (selected functions read, rest pattern-searched)

| File | Lines | What was read | What was only searched / not reached |
|---|---|---|---|
| `src/media_tools/media_export.c` | 1477 | `gf_dump_to_ogg` (start and sample loop), `gf_export_isom_copy_track`, head of `gf_media_export_webvtt_metadata`, head of `gf_media_export_six`, `gf_media_export_saf` (stream setup, sample loop), ESD handling at the top of `gf_media_export_filters` | `gf_dump_to_vobsub` body, `gf_media_export_isom`, sample loops of the WebVTT/SIX exporters, filter-session setup in `gf_media_export_filters` (lines ~1227-1450), `gf_media_export` |
| `src/isomedia/avc_ext.c` | 3613 | `nalu_merge_ps`, the config duplicators, `merge_*_config` heads, `AVC/HEVC/AV1/VP9_RewriteESDescriptorEx` (config parts), `AVC_HEVC_UpdateESD` (parts), `process_extractor` lines 138-200, `gf_isom_nalu_sample_rewrite` lines 401-510 and 556-650, the `*_config_get` getters, `av1c_box_read`; all `->config` dereferences in the file were listed and reviewed | `is_sample_idr` body, `gf_isom_nalu_sample_rewrite` lines 510-556 and 650-844, `gf_isom_check_mvc` (partly), the `*_config_new` / `*_config_update_ex` functions (only their config lines), `avcc_box_read` body, the oinf/linf entry readers and writers (3301-3613) |
| `src/isomedia/box_code_base.c` | 12737 | `trak`, `mdia`, `minf`, `moov`, `moof`, `stbl` read/on_child/size functions, `gf_isom_check_sample_desc`, `esds`, `sdp`/`rtp_hnti`, `reftype`, `saio`, `traf_box_read`, `mp4s`, `video_sample_entry_box_read` (head), `audio_sample_entry_on_child_box` and head of `audio_sample_entry_box_read`, `stri`; file-wide searches for unchecked allocations, `strlen` on optional strings, and `gf_isom_box_find_child` uses, with the hits reviewed | everything else: the large majority of the ~600 box read/write/size/del functions were NOT read. In particular not reached: `stsd`, `stts`/`ctts`/`stsc`/`stsz`/`stco` readers, `trun`/`tfhd`/`tfra`/`sidx`/`ssix`, `sgpd`/`sbgp`/`csgp`, `subs`, `pssh`/`senc`/`tenc`, `elst`, `udta`, `hdlr` read, text/metadata sample entries beyond their write functions, `emsg`, `prft`, and the fecr/fpar/FDT group |
| `applications/mp4box/filedump.c` | 4156 | regions of `DumpTrackInfo` (ESD, AVC/HEVC/AV1/AC3/VVC config, MPEG audio, scene, timecode branches), heads of `dump_isom_scene` and `dump_isom_scene_stats`, `PrintNode` (part), `dump_isom_nal_ex` (setup), `dump_isom_obu` (head), `dump_isom_xml` (part), `dump_mpeg2_ts` (setup), `revert_cache_file`, `rip_mpd` (part); file-wide searches for ESD/sample/config getters and NULL-returning string/alloc calls | `dump_stats`, `do_print_node` body, `PrintBuiltInNodes`, `dump_isom_rtp`, `dump_isom_timestamps`, sample loops of `dump_isom_nal_ex`, `dump_qt_prores`, `dump_isom_saps`, `dump_isom_ismacryp`, `dump_isom_timed_text`, `dump_isom_sdp`, `print_udta`, `dump_isom_udta`, `dump_isom_chapters`, `DumpMetaItem`, `dump_hevc_track_info` / `dump_vvc_track_info`, most of `DumpTrackInfo` lines 2313-2445 and 2880-3350, `DumpMovieInfo`, `on_m2ts_dump_event` |

## Skimmed (pattern search only, a few spots read)

| File | Lines | What was done | Not reached |
|---|---|---|---|
| `applications/mp4box/main.c` | 6315 | searched for ESD/sample getters, `strchr`/`strrchr`/`strstr` results, allocations, file opens; read `check_media_profile`, the ESD/sample part of `HintFile`, the KMS-URI track action, and about a dozen argument-parsing snippets | essentially all of the option parsing, `do_meta_act`, `do_tsel_act`, `do_track_act` (except one case), `do_itunes_tag` (a few lines), `do_dash`, `do_add_cat`, `do_export_tracks*`, `do_remux_file`, `mp4box_main` |
| `src/filters/reframe_nalu.c` | 3672 | searched for packet getters, list getters, allocations, `opid` guards; read the head of `naludmx_process` (2592-2645), `naludmx_start_nalu`, `naldmx_switch_timestamps` (head), a few parameter-set loops | `naludmx_check_dur` body, the hvcC/lhvC/vvcC/avcC builders, `naludmx_check_pid`, SEI processing, the three per-codec NAL parsers, the main NAL loop (2650-3330), finalize/probe |
| `src/media_tools/av_parsers.c` | 9944 | searched for unchecked allocations and for all `sps`/`pps`/`vps` pointer uses; read `gf_avc_parse_nalu`, `svc_parse_slice` (head), the heads of `avc/hevc/vvc_compute_poc` and their callers, `av1_add_obu_internal`, `gf_m4v_parser_new` | everything else: MPEG-4 Part 2 / MPEG-1/2 video parser, AAC/USAC config parsing, MP3/AC3/EAC3 header parsers, AV1 sequence/frame header parsing, VP9, ProRes, AVC SPS/PPS/SEI readers, HEVC VPS/SPS/PPS readers, VVC parameter-set readers, Vorbis/Opus/Theora config parsing, bitrate/PAR rewrite helpers |

## Things checked and deliberately not reported

- `MergeTrack` (track.c:474/484): `traf->tfhd` and `traf->trex` are validated by
  the caller in `isom_intern.c` before the call.
- `avc_compute_poc` after a failed `svc_parse_slice`: guarded at av_parsers.c:5920.
- `hevc_compute_poc` / `vvc_compute_poc`: only reached once the slice parser has
  assigned `si->sps`.
- `gf_isom_check_sample_desc` line 6598 (`Media->handler`): guaranteed by
  `mdia_box_read`.
- filedump.c 3757-3766 (`esd->decoderConfig` in the M2TS SL-packet handler): inside
  `#if 0`.
- drm_sample.c:405 is reported (id 17) but downgraded: its only in-tree caller
  pre-filters with `gf_isom_is_ismacryp_media`.

## Caveats on the findings

- Line numbers refer to the line of the first dereference named in each entry.
- Several entries group multiple unchecked allocations in one file (category
  `allocation-failure`); the `dereference` field lists the individual lines.
- Where the faulting instruction is inside a callee outside the scoped files
  (ids 10, 24, 25, 26, 29, 31, 46, 58), the entry points at the scoped call site
  that passes the NULL value, and names the callee line that faults.
- A recurring NULL source is an ESD parsed from a file without a decoder config
  or decoder-specific info. Whether `GetESD`/`Media_GetESD` can filter some of
  these cases for specific sample-entry types was not fully traced; entries that
  depend on it say so in `notes`.
- Two entries (ids 25 and 52) carry a note that I have a vague, non-specific
  recollection of crashes having been reported in those functions; both were
  derived from the code as read.

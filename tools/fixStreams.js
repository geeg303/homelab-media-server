module.exports = async (args) => {
  // fixStreams (Nov 28): make the stream list fit the output container so the mux doesn't fail with
  // "Could not write header". Output 1 = go on and encode. Output 2 (not wired) = leave the file as it is.
  // Never throws subtitles away when they are the only ones of their kind:
  //  - cover art (attached pictures, mjpeg/png/bmp/gif) -> removed (Plex shows its own artwork)
  //  - data streams -> removed
  //  - subtitles this ffmpeg can't read (codec unknown, e.g. S_TEXT/WEBVTT in MKV) -> SKIP the file (output 2)
  //  - eia_608 caption streams -> removed if other text subtitles exist, else SKIP
  //  - mkv: mov_text -> srt;  mp4: subrip/ass/ssa/webvtt -> mov_text, image subs (pgs/dvd) -> SKIP; attachments removed
  const cmd = args.variables.ffmpegCommand;
  const mp4 = String(cmd.container || '').toLowerCase() === 'mp4';
  const done = [];
  const skip = (why) => { args.jobLog('fixStreams: SKIP, file left unchanged: ' + why); return { outputFileObj: args.inputFileObj, outputNumber: 2, variables: args.variables }; };
  const rm = (s, why) => { s.removed = true; done.push(`#${s.index} ${s.codec_type}/${s.codec_name || 'unknown'} removed (${why})`); };
  const live = cmd.streams.filter((s) => !s.removed);
  // interlaced broadcast captures (field_order tt/bb/tb/bt): the encoder would weave fields into progressive frames
  // (combing on motion), and field-coded packets make the frame check fail anyway. Leave them as they are.
  const v0 = live.find((s) => s.codec_type === 'video');
  if (v0 && ['tt', 'bb', 'tb', 'bt'].includes(String(v0.field_order || '').toLowerCase())) return skip(`interlaced source (${v0.field_order})`);
  const subs = live.filter((s) => s.codec_type === 'subtitle');
  const unreadable = subs.filter((s) => !s.codec_name || s.codec_name === 'unknown' || s.codec_name === 'none');
  if (unreadable.length) return skip(`${unreadable.length} subtitle track(s) this ffmpeg cannot read (would be lost)`);
  const otherText = subs.some((s) => !['eia_608', 'hdmv_pgs_subtitle', 'dvd_subtitle', 'dvb_subtitle'].includes(s.codec_name));
  if (mp4 && subs.some((s) => ['hdmv_pgs_subtitle', 'dvd_subtitle', 'dvb_subtitle'].includes(s.codec_name))) return skip('image subtitles cannot go into mp4');
  for (const s of live) {
    const c = String(s.codec_name).toLowerCase();
    const pic = Number((s.disposition || {}).attached_pic) === 1;   // Tdarr re-labels these codec_type 'attachment'
    if (pic || (['video', 'attachment'].includes(s.codec_type) && ['mjpeg', 'png', 'bmp', 'gif'].includes(c))) rm(s, 'cover art');
    else if (s.codec_type === 'data') rm(s, 'data');
    else if (s.codec_type === 'attachment' && mp4) rm(s, 'mp4 has no attachments');
    else if (s.codec_type === 'subtitle') {
      if (c === 'eia_608') { if (otherText) rm(s, 'captions; other subtitles kept'); else return skip('eia_608 captions are the only subtitles'); }
      else if (!mp4 && c === 'mov_text') { s.outputArgs.push('-c:{outputIndex}', 'srt'); done.push(`#${s.index} mov_text -> srt`); }
      else if (mp4 && ['subrip', 'ass', 'ssa', 'webvtt', 'text'].includes(c)) { s.outputArgs.push('-c:{outputIndex}', 'mov_text'); done.push(`#${s.index} ${c} -> mov_text`); }
    }
  }
  args.jobLog('fixStreams: ' + (done.length ? done.join('; ') : 'nothing to change'));
  return { outputFileObj: args.inputFileObj, outputNumber: 1, variables: args.variables };
};

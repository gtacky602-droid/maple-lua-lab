// @gsts:entry
import { defineSignal, g } from 'genshin-ts/runtime/core';

const AudioBgm = defineSignal('Maple_AudioBgm', [
  ['cmd', 'str'],
  ['asset', 'float'],
  ['clipEnd', 'float'],
  ['volume', 'float'],
]);

g.server({ id: 1073741826, name: 'MAPLE_BGM_ROUTER', prefix: false })
  .onSignal(AudioBgm, (evt, f) => {
    const player = f.getSelfEntity() as any;
    if (evt.params.cmd === 'play') {
      const id = f.dataTypeConversion(evt.params.asset, 'int');
      const vol = f.dataTypeConversion(evt.params.volume, 'int');
      f.modifyPlayerBackgroundMusic(player, id, 0, evt.params.clipEnd, vol, true, 0, 1, true);
      f.startPausePlayerBackgroundMusic(player, true);
    } else if (evt.params.cmd === 'stop') {
      f.startPausePlayerBackgroundMusic(player, false);
    }
  });

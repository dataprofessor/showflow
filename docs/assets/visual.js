// Keep native playback available with or without the group controls.
for (const group of document.querySelectorAll(".sf-compare")) {
  const clips = [...group.querySelectorAll("video")];
  const toolbar = group.querySelector(".sf-playback");
  const output = group.querySelector("output");
  const sound = toolbar.querySelector("select");
  toolbar.hidden = false;
  let leader;
  let version = 0;

  function mix() {
    if (sound) clips.forEach((clip, i) => { clip.muted = i !== Number(sound.value); });
  }
  sound?.addEventListener("change", mix);

  function pause() {
    version++;
    leader = null;
    clips.forEach(clip => clip.pause());
  }

  function ready(clip) {
    if (clip.readyState >= 3) return Promise.resolve();
    return new Promise((resolve, reject) => {
      const cleanup = () => {
        clip.removeEventListener("canplay", loaded);
        clip.removeEventListener("error", failed);
      };
      function loaded() { cleanup(); resolve(); }
      function failed() { cleanup(); reject(); }
      clip.addEventListener("canplay", loaded);
      clip.addEventListener("error", failed);
      clip.load();
    });
  }

  toolbar.querySelector("button").onclick = async () => {
    pause();
    const current = version;
    output.textContent = "Loading clips…";
    mix();
    try {
      await Promise.all(clips.map(ready));
      if (current !== version) return;
      output.textContent = "";
      leader = clips.reduce((a, b) => a.duration >= b.duration ? a : b);
      await Promise.all(clips.map(clip => {
        clip.currentTime = 0;
        clip.playbackRate = 1;
        return clip.play();
      }));
    } catch {
      if (current !== version) return;
      pause();
      output.textContent = "Use the individual players to watch these clips.";
    }
  };
  toolbar.querySelectorAll("button")[1].onclick = () => {
    pause();
    output.textContent = "";
  };
  for (const clip of clips) {
    clip.addEventListener("timeupdate", () => {
      if (clip !== leader || clip.paused) return;
      for (const other of clips) {
        if (!other.paused && !other.seeking && Math.abs(other.currentTime - clip.currentTime) > .1)
          other.currentTime = Math.min(clip.currentTime, other.duration);
      }
    });
    clip.addEventListener("ended", () => {
      if (clip === leader) leader = null;
    });
  }
}

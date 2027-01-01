for (const player of document.querySelectorAll(".lab-film")) {
  const film = player.querySelector("video");
  const chapters = [...player.querySelectorAll("button[data-start]")];
  for (const chapter of chapters) {
    chapter.addEventListener("click", () => {
      film.currentTime = Number(chapter.dataset.start);
      film.play().catch(() => film.focus());
      // On phones, later chapters can be a full screen below the player.
      // Keep keyboard focus on the button so Tab still moves to the next chapter.
      const bounds = film.getBoundingClientRect();
      if (bounds.top < 0 || bounds.bottom > window.innerHeight) {
        film.scrollIntoView({ block: "center" });
      }
    });
  }
  film.addEventListener("timeupdate", () => {
    const current = chapters.findLast((button) => Number(button.dataset.start) <= film.currentTime);
    for (const chapter of chapters) {
      if (chapter === current) chapter.setAttribute("aria-current", "time");
      else chapter.removeAttribute("aria-current");
    }
  });
}

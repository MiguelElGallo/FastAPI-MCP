// Seek inside the page so keyboard and touch users can return to the same chapter.
const film = document.querySelector("#walkthrough");
if (film) {
  const chapters = [...document.querySelectorAll(".lab-chapters button")];
  for (const chapter of chapters) {
    chapter.addEventListener("click", () => {
      film.currentTime = Number(chapter.dataset.start);
      film.play().catch(() => film.focus());
    });
  }
  film.addEventListener("timeupdate", () => {
    const current = chapters.findLast(button => Number(button.dataset.start) <= film.currentTime);
    for (const chapter of chapters) {
      if (chapter === current) chapter.setAttribute("aria-current", "time");
      else chapter.removeAttribute("aria-current");
    }
  });
}

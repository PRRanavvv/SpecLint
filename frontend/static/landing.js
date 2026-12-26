// The page works without this file. It only adds the light and dark switch.
const toggle = document.getElementById("themeToggle");
toggle.hidden = false;
toggle.addEventListener("click", () => {
  const theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = theme;
  try {
    localStorage.setItem("speclint-stone-theme", theme);
  } catch {
    // Storage is blocked: the choice lasts until the page is closed.
  }
});

/* Pricing page: only the menu. The home page's animations live in main.js, which expects the home page. */
const nav = document.querySelector(".nav"), menu = document.getElementById("menu"), burger = document.querySelector(".burger");
const setMenu = open => { menu.classList.toggle("open", open); burger.setAttribute("aria-expanded", open); };
burger.onclick = () => setMenu(!menu.classList.contains("open"));
menu.onclick = e => { if (e.target.closest("a")) setMenu(false); };
addEventListener("keydown", e => { if (e.key === "Escape" && menu.classList.contains("open")) { setMenu(false); burger.focus(); } });
document.addEventListener("click", e => { if (!e.target.closest(".nav")) setMenu(false); });
addEventListener("scroll", () => nav.classList.toggle("stuck", scrollY > 8), {passive: true});

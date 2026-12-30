const menu = document.getElementById("menu");
menu.addEventListener("click", () => {
  const open = document.getElementById("nav").classList.toggle("open");
  menu.setAttribute("aria-expanded", open);
});

const toast = document.getElementById("toast");
let timer;
function showToast(text) {
  toast.textContent = text;
  toast.style.display = "block";
  clearTimeout(timer);
  timer = setTimeout(() => (toast.style.display = "none"), 2000);
}

const csrf = document.querySelector('meta[name="csrf"]').content;
document.querySelectorAll(".add").forEach((button) => {
  button.addEventListener("click", async () => {
    try {
      const res = await fetch(`/cart/add/${button.dataset.id}`, {
        method: "POST",
        headers: { "X-CSRF": csrf },
      });
      if (!res.ok) throw new Error();
      document.getElementById("count").textContent = (await res.json()).count;
      showToast("Added to cart");
    } catch {
      showToast("Couldn't add. Reload the page and try again.");
    }
  });
});

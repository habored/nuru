(() => {
  for (const icon of document.querySelectorAll("img.iconify-icon")) {
    if (icon.complete && !icon.naturalWidth) {
      icon.remove();
    } else if (!icon.complete) {
      icon.addEventListener("error", () => icon.remove(), { once: true });
    }
  }

  document.body.dataset.pageReady = "true";
})();

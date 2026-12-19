const toggle = document.getElementById("languageToggle");
const savedLanguage = localStorage.getItem("agrowise-language");
let currentLanguage = savedLanguage === "kn" ? "kn" : "en";

function applyLanguage() {
  document.documentElement.lang = currentLanguage;
  document.querySelectorAll("[data-en][data-kn]").forEach((element) => {
    element.textContent = element.dataset[currentLanguage];
  });
  document.querySelectorAll("[data-placeholder-en][data-placeholder-kn]").forEach((element) => {
    element.placeholder = element.dataset[`placeholder${currentLanguage === "kn" ? "Kn" : "En"}`];
  });
  document.querySelectorAll("[data-value-en][data-value-kn]").forEach((element) => {
    element.value = element.dataset[`value${currentLanguage === "kn" ? "Kn" : "En"}`];
  });
  if (toggle) toggle.textContent = currentLanguage === "en" ? "ಕನ್ನಡ" : "English";
  document.dispatchEvent(new CustomEvent("languagechange", {detail: {language: currentLanguage}}));
}

if (toggle) {
  toggle.addEventListener("click", () => {
    currentLanguage = currentLanguage === "en" ? "kn" : "en";
    localStorage.setItem("agrowise-language", currentLanguage);
    applyLanguage();
  });
}
applyLanguage();

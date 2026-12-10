const translations = new Map();
const attributes = [
  ["data-i18n", "text"],
  ["data-i18n-aria-label", "aria-label"],
  ["data-i18n-alt", "alt"],
  ["data-i18n-placeholder", "placeholder"],
  ["data-i18n-title", "title"],
];
const selector = attributes.map(([dataAttribute]) => `[${dataAttribute}]`).join(",");

export function loadMessages(language) {
  if (language !== "vi" && language !== "en") {
    throw new RangeError(`Unsupported language: ${language}`);
  }
  if (!translations.has(language)) {
    const pending = fetch(new URL(`${language}.json`, import.meta.url)).then(response => {
      if (!response.ok) throw new Error(`Language catalog returned HTTP ${response.status}`);
      return response.json();
    }).catch(error => {
      translations.delete(language);
      throw error;
    });
    translations.set(language, pending);
  }
  return translations.get(language);
}

export function applyMessages(root, messages) {
  const targets = [...root.querySelectorAll(selector)];
  if (root.matches?.(selector)) targets.unshift(root);
  for (const element of targets) {
    for (const [dataAttribute, target] of attributes) {
      const key = element.getAttribute(dataAttribute);
      if (key === null || !Object.hasOwn(messages, key) || typeof messages[key] !== "string") continue;
      const value = messages[key];
      if (target === "text") {
        if (!element.childElementCount && element.textContent !== value) element.textContent = value;
      } else if (element.getAttribute(target) !== value) {
        element.setAttribute(target, value);
      }
    }
  }
}

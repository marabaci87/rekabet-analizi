() => {
  const seen = new Set(), items = [];
  for (const a of document.querySelectorAll('a[href*="-p-"], a[href*="-pm-"]')) {
    const url = new URL(a.getAttribute("href"), location.origin).href.split("?")[0];
    if (seen.has(url) || !/hepsiburada\.com\/[^/]+-pm?-[A-Z0-9]+$/.test(url)) continue;
    seen.add(url);
    const card = a.closest("li, article") || a;
    items.push({ url, id: url.split("-").pop(), brand: "", name: (a.getAttribute("title") || card.innerText || "").replace(/\s+/g, " ").slice(0, 200), price: null, image: "" });
  }
  return { total: items.length, items };
}

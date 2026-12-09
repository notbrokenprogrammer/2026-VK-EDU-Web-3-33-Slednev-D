"use strict";

const searchForm = document.querySelector("[data-search-url]");
const searchField = document.getElementById("site-search");
const searchResults = document.getElementById("search-results");
let searchTimer;
let searchRequest;

function hideSuggestions() {
    clearTimeout(searchTimer);
    searchRequest?.abort();
    searchResults.hidden = true;
    searchResults.replaceChildren();
}

searchField.addEventListener("input", () => {
    hideSuggestions();
    const text = searchField.value.trim();
    if (text.length < 2) return;

    searchTimer = setTimeout(async () => {
        const request = new AbortController();
        searchRequest = request;
        try {
            const params = new URLSearchParams({ q: text });
            const response = await fetch(searchForm.dataset.searchUrl + "?" + params, { signal: request.signal });
            if (!response.ok) return;
            const { results } = await response.json();
            if (request.signal.aborted) return;

            for (const result of results) {
                const row = document.createElement("li");
                row.className = "list-group-item p-0";
                const link = document.createElement("a");
                link.className = "d-block px-3 py-2 text-decoration-none";
                link.href = result.url;
                link.textContent = result.title;
                row.append(link);
                searchResults.append(row);
            }
            searchResults.hidden = results.length === 0;
        } catch (error) {
            if (!request.signal.aborted) console.warn("Подсказки поиска недоступны.", error);
        }
    }, 300);
});

searchForm.addEventListener("keydown", event => {
    if (event.key === "Escape") {
        hideSuggestions();
        searchField.focus();
    }
});
searchForm.addEventListener("focusout", event => {
    if (!searchForm.contains(event.relatedTarget)) hideSuggestions();
});

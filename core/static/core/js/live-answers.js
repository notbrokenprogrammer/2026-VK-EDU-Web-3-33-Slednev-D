"use strict";

const answersSection = document.getElementById("answers");
if (answersSection?.dataset.websocket && typeof Centrifuge !== "undefined") {
    const options = answersSection.dataset;
    const socketUrl = new URL(options.websocket, window.location.href);
    socketUrl.protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const client = new Centrifuge(socketUrl.href, {
        getToken: async () => {
            const response = await fetch(options.tokenUrl);
            if (!response.ok) throw new Error("Не удалось получить токен обновлений.");
            return (await response.json()).token;
        },
    });
    const subscription = client.newSubscription("answers:" + options.question);
    let updates = Promise.resolve();

    async function showAnswer(id) {
        if (document.getElementById("answer-" + id)) return;
        if (options.page !== "1") {
            document.getElementById("new-answer-alert").hidden = false;
            return;
        }

        const url = options.updateUrl.replace(/\/0\/$/, "/" + id + "/");
        const response = await fetch(url);
        if (!response.ok) throw new Error("Не удалось загрузить новый ответ.");
        const answer = await response.json();

        document.getElementById("no-answers")?.remove();
        document.getElementById("answer-list").insertAdjacentHTML("beforeend", answer.html);
        document.getElementById("answers-title").textContent = "Ответы: " + answer.count;
        document.getElementById("answer-pages").innerHTML = answer.pagination;
    }

    subscription.on("publication", ({ data }) => {
        if (!Number.isSafeInteger(data.answerId) || data.answerId < 1) return;
        updates = updates.then(() => showAnswer(data.answerId)).catch(error => {
            console.warn(error);
            document.getElementById("new-answer-alert").hidden = false;
        });
    });
    subscription.subscribe();
    client.connect();
}

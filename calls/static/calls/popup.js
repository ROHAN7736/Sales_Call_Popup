(function () {
  const csrf = document.querySelector('meta[name="csrf"]').content;
  const statusEl = document.getElementById("live");
  const overlay = document.getElementById("overlay");
  const popup = document.getElementById("popup");

  function el(tag, text, className) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  function field(tag, placeholder) {
    const node = el(tag);
    node.placeholder = placeholder;
    return node;
  }

  function infoRow(label, value) {
    const row = el("div", undefined, "row");
    row.append(el("span", label), el("span", value));
    return row;
  }

  function historyBlock(history) {
    const block = el("div", undefined, "past");
    block.append(el("h3", "Previous conversations"));
    history.forEach((item) => {
      const line = el("div", item.note || "No notes saved");
      line.append(el("small", item.by + " · " + item.when));
      block.append(line);
    });
    return block;
  }

  function showPopup(data) {
    popup.replaceChildren();
    popup.className = data.is_new ? "fresh" : "";
    popup.append(el("div", "Incoming call", "ring"));
    popup.append(el("h2", data.is_new ? "New caller" : data.name));
    popup.append(el("div", data.phone + " · " + data.time, "sub"));

    if (!data.is_new) {
      popup.append(
        infoRow("Interested in", data.interest || "-"),
        infoRow("Address", data.address || "-"),
        infoRow("Stage", data.stage),
        infoRow("Referral", data.source || "-")
      );
    }
    popup.append(
      infoRow("Total calls", String(data.total_calls)),
      infoRow("Last handled by", data.last_handled_by || "-")
    );
    popup.append(el("div", data.opening_line, "hint"));
    if (data.history.length) popup.append(historyBlock(data.history));

    const name = data.is_new ? field("input", "Name") : null;
    const interest = data.is_new ? field("input", "Product or service") : null;
    const source = data.is_new ? field("input", "Referral or pipeline") : null;
    const stage = el("select");
    data.stages.forEach((s) => {
      const option = el("option", s);
      option.selected = s === (data.stage || "Enquiry");
      stage.append(option);
    });
    const notes = field("textarea", "What was discussed?");
    notes.rows = 3;
    [name, interest, source].filter(Boolean).forEach((n) => popup.append(n));
    popup.append(stage, notes);

    const save = el("button", "Save", "primary");
    const close = el("button", "Close");
    close.onclick = () => (overlay.style.display = "none");
    save.onclick = async () => {
      save.disabled = true;
      const response = await fetch("/api/calls/" + data.call_id + "/save/", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
        body: JSON.stringify({
          name: name ? name.value : "",
          interest: interest ? interest.value : "",
          source: source ? source.value : "",
          stage: stage.value,
          notes: notes.value,
        }),
      });
      if (response.ok) {
        overlay.style.display = "none";
        document.dispatchEvent(new CustomEvent("call:saved"));
      } else {
        save.disabled = false;
        alert("Could not save. Please try again.");
      }
    };
    const actions = el("div", undefined, "actions");
    actions.append(close, save);
    popup.append(actions);

    overlay.style.display = "flex";
    document.dispatchEvent(new CustomEvent("call:incoming", { detail: data }));
  }

  function connect() {
    const scheme = location.protocol === "https:" ? "wss://" : "ws://";
    const socket = new WebSocket(scheme + location.host + "/ws/calls/");
    socket.onopen = () => {
      statusEl.textContent = "Listening for calls";
      statusEl.className = "live on";
    };
    socket.onclose = () => {
      statusEl.textContent = "Reconnecting";
      statusEl.className = "live";
      setTimeout(connect, 2000);
    };
    socket.onmessage = (event) => showPopup(JSON.parse(event.data));
  }

  connect();
})();

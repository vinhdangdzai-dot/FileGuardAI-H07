(() => {
  const messages = JSON.parse(document.getElementById('display-messages').textContent);
  window.cgsText = text => Object.hasOwn(messages, text) ? messages[text] : text;
})();

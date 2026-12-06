// Pede confirmação antes de enviar formulários marcados com data-confirmar.
document.addEventListener("submit", (evento) => {
  const mensagem = evento.target.dataset && evento.target.dataset.confirmar;
  if (mensagem && !window.confirm(mensagem)) {
    evento.preventDefault();
  }
});

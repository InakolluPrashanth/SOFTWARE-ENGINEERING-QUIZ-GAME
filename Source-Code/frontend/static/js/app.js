/* Browser-side interactions for the Software Engineering Quiz Game. */
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (!window.confirm(form.dataset.confirm)) {
        event.preventDefault();
      }
    });
  });

  const quizForm = document.getElementById("quizForm");
  if (!quizForm) return;

  const actionField = document.getElementById("action");
  const timerDisplay = document.getElementById("timer");
  let secondsLeft = Number.parseInt(quizForm.dataset.timeLeft, 10);

  document.querySelectorAll("[data-quiz-action]").forEach((button) => {
    button.addEventListener("click", () => {
      actionField.value = button.dataset.quizAction;
    });
  });

  if (!Number.isFinite(secondsLeft) || !timerDisplay || !actionField) return;

  function updateTimer() {
    if (secondsLeft <= 0) {
      actionField.value = "submit";
      quizForm.requestSubmit();
      return;
    }

    const minutes = Math.floor(secondsLeft / 60);
    const seconds = secondsLeft % 60;
    timerDisplay.textContent =
      String(minutes).padStart(2, "0") + ":" +
      String(seconds).padStart(2, "0");

    secondsLeft -= 1;
    window.setTimeout(updateTimer, 1000);
  }

  updateTimer();
});

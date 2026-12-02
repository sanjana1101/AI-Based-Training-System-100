document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".quiz-options button").forEach((button) => {
    button.addEventListener("click", () => {
      const feedback = button.closest(".quick-check").querySelector(".quiz-feedback");
      const options = button.closest(".quiz-options").querySelectorAll("button");
      options.forEach((item) => { item.disabled = false; item.style.borderColor = ""; });
      if (button.dataset.correct === "true") {
        feedback.textContent = "Correct! A function is defined with the def keyword.";
        feedback.className = "quiz-feedback good";
        button.style.borderColor = "#188457";
      } else {
        feedback.textContent = "Not quite. Review the example and try again.";
        feedback.className = "quiz-feedback try";
        button.style.borderColor = "#b14c40";
      }
    });
  });
});

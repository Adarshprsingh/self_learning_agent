// The ThreeUI iframe forbids native form submissions. Route activation
// (including Enter in a field) to the authored local demo handler only.
const form = document.getElementById("foot-form");
form.querySelector('button[type="submit"]').addEventListener("click", (event) => {
  event.preventDefault();
  form.dispatchEvent(new SubmitEvent("submit", {
    bubbles: true, cancelable: true, submitter: event.currentTarget
  }));
});

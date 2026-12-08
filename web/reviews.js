"use strict";

const reviewStatus = byId("review-status");
const reviewForm = byId("review-form");
const reviewSubmit = byId("review-submit");

async function loadReviews() {
  const data = await getJson("./api/public-summary");
  showFacts(byId("public-metrics"), [
    ["Lượt mở trang",formatNumber.format(data.pageViews)],
    ["Trình duyệt đã ghé",formatNumber.format(data.browsers)],
    ["Đánh giá trung bình",data.rating === null ? "Chưa có đánh giá"
      : formatNumber.format(data.rating) + "/5 · " + data.reviewCount + " đánh giá"]
  ]);
  byId("reviews").replaceChildren(...data.reviews.map(review => {
    const item = document.createElement("li");
    const author = document.createElement("strong");
    author.textContent = review.author + " · " + review.stars + "/5";
    const comment = document.createElement("span");
    comment.className = "reference-note";
    comment.textContent = review.comment;
    item.append(author,comment);
    return item;
  }));
  reviewStatus.textContent = data.reviewCount ? "" : "Chưa có nhận xét.";
}

getJson("./api/account").then(data => {
  reviewForm.hidden = !data.user;
  byId("review-login").hidden = Boolean(data.user);
}).catch(error => { reviewStatus.textContent = error.message; });
loadReviews().catch(error => { reviewStatus.textContent = error.message; });

reviewForm.addEventListener("submit", async event => {
  event.preventDefault();
  reviewSubmit.disabled = true;
  try {
    await sendJson("./api/reviews",{
      stars:Number(byId("review-stars").value),comment:byId("review-comment").value
    });
    await loadReviews();
    reviewForm.reset();
    reviewStatus.textContent = "Đã lưu đánh giá của bạn.";
  } catch (error) {
    reviewStatus.textContent = error.message;
  } finally {
    reviewSubmit.disabled = false;
  }
});

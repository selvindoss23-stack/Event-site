/* Sri Santhosh Event Management — Storytelling & Interactive Event Builder */

(() => {
  const appDataEl = document.getElementById("app-data");
  if (!appDataEl) return;

  const appData = JSON.parse(appDataEl.textContent);
  const chapters = appData.chapters || [];
  const allServices = appData.services || [];

  const selectedServiceNames = new Set();

  const chaptersContainer = document.getElementById("chaptersContainer");
  const serviceChipGrid = document.getElementById("serviceChipGrid");
  const selectedCountPill = document.getElementById("selectedCountPill");
  const floatingStoryPill = document.getElementById("floatingStoryPill");
  const floatingPillText = document.getElementById("floatingPillText");

  function renderChapters() {
    chaptersContainer.innerHTML = chapters
      .map((chapter, idx) => {
        const reversedClass = idx % 2 === 1 ? "chapter-row--reversed" : "";
        const servicesHtml = chapter.services
          .map((svc) => {
            const detailsHtml = (svc.details || [])
              .map((item) => `<li>${escapeHtml(item)}</li>`)
              .join("");

            return `
              <article class="service-card" data-service-name="${escapeAttr(svc.name)}">
                <div class="service-card-top">
                  <div>
                    <span class="service-badge">${escapeHtml(svc.badge)}</span>
                    <h3>${escapeHtml(svc.name)}</h3>
                  </div>
                  <button
                    type="button"
                    class="toggle-service-btn"
                    data-service-toggle="${escapeAttr(svc.name)}"
                  >
                    + Add to Story
                  </button>
                </div>
                <p>${escapeHtml(svc.summary)}</p>
                <ul class="service-details">${detailsHtml}</ul>
              </article>
            `;
          })
          .join("");

        return `
          <section id="${escapeAttr(chapter.id)}" class="chapter-section">
            <div class="container">
              <div class="chapter-row ${reversedClass}">
                <div class="chapter-media reveal-up">
                  <div class="chapter-frame">
                    <img src="${escapeAttr(chapter.image)}" alt="${escapeAttr(chapter.image_alt)}" loading="lazy" />
                    <span class="chapter-time-badge">${escapeHtml(chapter.time_of_day)}</span>
                  </div>
                </div>
                <div class="chapter-content reveal-up delay-1">
                  <span class="chapter-pill">${escapeHtml(chapter.numeral)}</span>
                  <h2 class="chapter-title">${escapeHtml(chapter.title)}</h2>
                  <p class="chapter-narrative">${escapeHtml(chapter.narrative)}</p>
                  <div class="service-stack">
                    ${servicesHtml}
                  </div>
                </div>
              </div>
            </div>
          </section>
        `;
      })
      .join("");
  }

  function renderServiceChips() {
    serviceChipGrid.innerHTML = allServices
      .map(
        (svc) => `
          <button
            type="button"
            class="service-chip"
            data-service-toggle="${escapeAttr(svc.name)}"
          >
            ${escapeHtml(svc.name)}
          </button>
        `
      )
      .join("");
  }

  function syncSelectionUI() {
    const count = selectedServiceNames.size;
    selectedCountPill.textContent = `${count} Selected`;

    if (count > 0) {
      floatingStoryPill.hidden = false;
      floatingPillText.textContent =
        count === 1 ? "1 service in your story" : `${count} services in your story`;
    } else {
      floatingStoryPill.hidden = true;
    }

    document.querySelectorAll("[data-service-toggle]").forEach((btn) => {
      const name = btn.getAttribute("data-service-toggle");
      const active = selectedServiceNames.has(name);
      btn.classList.toggle("active", active);
      if (btn.classList.contains("toggle-service-btn")) {
        btn.textContent = active ? "✓ In Your Story" : "+ Add to Story";
      }
    });

    document.querySelectorAll(".service-card").forEach((card) => {
      const name = card.getAttribute("data-service-name");
      card.classList.toggle("is-selected", selectedServiceNames.has(name));
    });
  }

  document.addEventListener("click", (event) => {
    const toggleBtn = event.target.closest("[data-service-toggle]");
    if (!toggleBtn) return;

    const serviceName = toggleBtn.getAttribute("data-service-toggle");
    if (selectedServiceNames.has(serviceName)) {
      selectedServiceNames.delete(serviceName);
    } else {
      selectedServiceNames.add(serviceName);
    }
    syncSelectionUI();
  });

  // Scroll Reveal & Story Rail Tracking
  function initObservers() {
    const revealEls = document.querySelectorAll(".reveal-up");
    const revealObserver = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            revealObserver.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12 }
    );
    revealEls.forEach((el) => revealObserver.observe(el));

    const railDots = document.querySelectorAll(".rail-dot");
    const sections = Array.from(railDots)
      .map((dot) => document.getElementById(dot.dataset.target))
      .filter(Boolean);

    const sectionObserver = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          const id = entry.target.id;
          railDots.forEach((dot) => {
            dot.classList.toggle("active", dot.dataset.target === id);
          });
        });
      },
      { rootMargin: "-35% 0px -45% 0px", threshold: 0.01 }
    );
    sections.forEach((sec) => sectionObserver.observe(sec));
  }

  // Booking Form Submission
  function initBookingForm() {
    const form = document.getElementById("bookingForm");
    const formError = document.getElementById("formError");
    const submitBtn = document.getElementById("submitBtn");
    const successPanel = document.getElementById("formSuccessPanel");
    const successMessage = document.getElementById("successMessage");
    const whatsappSendLink = document.getElementById("whatsappSendLink");
    const newInquiryBtn = document.getElementById("newInquiryBtn");

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      formError.hidden = true;

      const payload = {
        client_name: form.client_name.value.trim(),
        client_phone: form.client_phone.value.trim(),
        event_type: form.event_type.value.trim(),
        event_date: form.event_date.value.trim(),
        venue: form.venue.value.trim(),
        guest_count: form.guest_count.value.trim(),
        additional_requirements: form.additional_requirements.value.trim(),
        selected_services: Array.from(selectedServiceNames),
      };

      submitBtn.disabled = true;
      submitBtn.querySelector("span").textContent = "Saving Your Story...";

      try {
        const res = await fetch("/api/inquiries", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json();

        if (!res.ok) {
          formError.textContent = data.error || "Please check your details and try again.";
          formError.hidden = false;
          return;
        }

        successMessage.textContent = `${data.message} Reference ID: ${data.inquiry.id}`;
        whatsappSendLink.href = data.whatsapp_url;
        successPanel.hidden = false;
        submitBtn.hidden = true;
      } catch (err) {
        formError.textContent = "Network error while saving your inquiry. Please try again.";
        formError.hidden = false;
      } finally {
        submitBtn.disabled = false;
        submitBtn.querySelector("span").textContent = "Save & Send Event Inquiry";
      }
    });

    newInquiryBtn.addEventListener("click", () => {
      form.reset();
      successPanel.hidden = true;
      submitBtn.hidden = false;
    });
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function escapeAttr(str) {
    return escapeHtml(str);
  }

  renderChapters();
  renderServiceChips();
  syncSelectionUI();
  initObservers();
  initBookingForm();
})();

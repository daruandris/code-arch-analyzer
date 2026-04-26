export class InfoPanel {
	constructor(panelElement) {
		this.panelElement = panelElement;
		this.offcanvas = this._createOffcanvas(panelElement);

		document.addEventListener("click", (event) =>
			this._handleDocumentClick(event),
		);
	}

	open(targetId = "info-overview") {
		if (!this.panelElement || !this.offcanvas) return;

		const scrollToTarget = () => this._scrollToTarget(targetId);

		if (this.panelElement.classList.contains("show")) {
			scrollToTarget();
			return;
		}

		this.panelElement.addEventListener("shown.bs.offcanvas", scrollToTarget, {
			once: true,
		});
		this.offcanvas.show();
	}

	_handleDocumentClick(event) {
		const trigger = event.target.closest("[data-info-target]");
		if (!trigger) return;

		event.preventDefault();
		event.stopPropagation();

		this.open(trigger.dataset.infoTarget);
	}

	_createOffcanvas(panelElement) {
		if (!panelElement || !window.bootstrap?.Offcanvas) return null;
		return window.bootstrap.Offcanvas.getOrCreateInstance(panelElement);
	}

	_scrollToTarget(targetId) {
		const target = document.getElementById(targetId);
		if (!target || !this.panelElement.contains(target)) return;

		target.scrollIntoView({ block: "start", behavior: "smooth" });
		target.classList.add("info-section-focus");

		window.setTimeout(() => {
			target.classList.remove("info-section-focus");
		}, 1200);
	}
}

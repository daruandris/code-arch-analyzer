export class InfoPanel {
	constructor(panelElement) {
		this.panelElement = panelElement;
		this.offcanvas =
			panelElement && window.bootstrap?.Offcanvas
				? window.bootstrap.Offcanvas.getOrCreateInstance(panelElement)
				: null;

		document.addEventListener("click", (e) => this._onClick(e));
	}

	open(targetId = "info-overview") {
		if (!this.panelElement || !this.offcanvas) return;

		const scrollToTarget = () => {
			const target = document.getElementById(targetId);
			if (target && this.panelElement.contains(target)) {
				target.scrollIntoView({ block: "start", behavior: "smooth" });
				target.classList.add("info-section-focus");
				setTimeout(() => target.classList.remove("info-section-focus"), 1200);
			}
		};

		if (this.panelElement.classList.contains("show")) {
			scrollToTarget();
		} else {
			this.panelElement.addEventListener("shown.bs.offcanvas", scrollToTarget, {
				once: true,
			});
			this.offcanvas.show();
		}
	}

	_onClick(event) {
		const trigger = event.target.closest("[data-info-target]");
		if (!trigger) return;

		event.preventDefault();
		event.stopPropagation();
		this.open(trigger.dataset.infoTarget);
	}
}

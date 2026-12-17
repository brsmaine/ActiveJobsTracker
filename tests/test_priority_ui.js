const assert = require("assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");

class Element {
	constructor() {
		this.listeners = {};
		this.dataset = {};
		this.attributes = {};
		this.classes = new Set();
		this.classList = {
			add: (...names) => names.forEach(name => this.classes.add(name)),
			remove: (...names) => names.forEach(name => this.classes.delete(name)),
			toggle: (name, force) => force ? this.classes.add(name) : this.classes.delete(name)
		};
	}
	addEventListener(name, callback) { this.listeners[name] = callback; }
	setAttribute(name, value) { this.attributes[name] = value; }
	removeAttribute(name) { delete this.attributes[name]; }
	closest(selector) { return selector === "th" ? this.header : this.row; }
}

const tbody = new Element();
tbody.rows = [];
tbody.contains = row => tbody.rows.includes(row);
tbody.querySelectorAll = () => tbody.rows.filter(row => row.classes.has("row-selected"));
tbody.appendChild = row => {
	tbody.rows.splice(tbody.rows.indexOf(row), 1);
	tbody.rows.push(row);
};

const buttons = Array.from({ length: 6 }, (_, index) => {
	const button = new Element();
	button.dataset.sortColumn = String(index);
	button.header = new Element();
	return button;
});
const table = {
	querySelector: () => tbody,
	querySelectorAll: selector => selector === ".sort-button" ? buttons : buttons.map(button => button.header)
};

function makeRow(job, priority, status, client, folder, notes) {
	const row = new Element();
	row.row = row;
	row.dataset.sid = job;
	row.scrollIntoView = options => { row.scrollOptions = options; };
	const select = new Element();
	select.dataset.original = priority;
	select.dataset.level = Number(priority) >= 1 && Number(priority) <= 20 ? priority : "";
	select.dataset.sid = job;
	select.value = priority;
	const message = { textContent: "" };
	select.parentElement = { querySelector: () => message };
	select.querySelector = () => null;
	select.row = row;
	const noteButton = new Element();
	noteButton.dataset.notes = JSON.stringify(notes);
	noteButton.dataset.jobNo = job;
	noteButton.row = row;
	row.select = select;
	row.noteButton = noteButton;
	row.cells = [
		{ textContent: job, dataset: {} },
		{ querySelector: () => select },
		{ textContent: status || "—", dataset: { sortValue: status } },
		{ textContent: folder, dataset: {} },
		{ textContent: client, dataset: {} },
		{ querySelector: () => noteButton }
	];
	return row;
}

const rowA = makeRow("10", "", "", "Zulu", "", "");
const rowB = makeRow("2", "1", "cad", "Alpha", "Folder 10", "Zebra");
const rowC = makeRow("3", "10", "field", "Beta", "Folder 2", "Apple");
tbody.rows.push(rowA, rowB, rowC);
const elements = {};
for (const id of ["notes-dialog", "notes-form", "notes-text", "new-note", "notes-title", "notes-error", "notes-status", "notes-close", "notes-save"]) {
	elements[id] = new Element();
}
elements["notes-dialog"].close = () => { elements["notes-dialog"].open = false; };
elements["notes-dialog"].showModal = () => { elements["notes-dialog"].open = true; };
elements["notes-text"].readOnly = true;
elements["new-note"].focus = () => {};
let response = { ok: true, status: 200, json: async () => ({ success: true }) };
let lastRequest;
let confirmDiscard = false;
const document = {
	getElementById: id => id === "priority-table" ? table : elements[id],
	querySelectorAll: selector => selector === ".priority-select" ? tbody.rows.map(row => row.select) : tbody.rows.map(row => row.noteButton)
};
vm.runInNewContext(fs.readFileSync(path.join(__dirname, "..", "jobs", "static", "priority.js"), "utf8"), {
	document, fetch: async (url, options) => { lastRequest = { url, body: JSON.parse(options.body) }; return response; },
	window: { location: { search: "?job=10" }, confirm: () => confirmDiscard }, URLSearchParams, console
});
const jobs = () => tbody.rows.map(row => row.cells[0].textContent).join(",");

async function run() {
	assert.strictEqual(jobs(), "2,3,10");
	assert.strictEqual(buttons[1].header.attributes["aria-sort"], "ascending");
	assert(rowA.classes.has("row-selected"));
	assert.strictEqual(rowA.scrollOptions.block, "center");
	tbody.listeners.click({ target: rowB.select });
	assert(rowB.classes.has("row-selected"));
	tbody.listeners.focusin({ target: rowA.select });
	assert(rowA.classes.has("row-selected"));
	assert(!rowB.classes.has("row-selected"));

	buttons[0].listeners.click();
	assert.strictEqual(jobs(), "2,3,10");
	assert.strictEqual(buttons[0].header.attributes["aria-sort"], "ascending");
	buttons[0].listeners.click();
	assert.strictEqual(jobs(), "10,3,2");
	assert.strictEqual(buttons[0].header.attributes["aria-sort"], "descending");
	assert(rowA.classes.has("row-selected"));

	buttons[1].listeners.click();
	assert.strictEqual(jobs(), "2,3,10");
	assert.strictEqual(buttons[0].header.attributes["aria-sort"], undefined);
	buttons[1].listeners.click();
	assert.strictEqual(jobs(), "3,2,10");
	rowB.select.value = "5";
	await rowB.select.listeners.change();
	assert.strictEqual(rowB.select.dataset.original, "5");
	assert.strictEqual(rowB.select.dataset.level, "5");
	assert.strictEqual(jobs(), "3,2,10");
	rowB.select.value = "1";
	response = { ok: false, status: 500, json: async () => ({ success: false, error: "failure" }) };
	await rowB.select.listeners.change();
	assert.strictEqual(rowB.select.value, "5");
	assert.strictEqual(rowB.select.dataset.level, "5");
	assert.strictEqual(jobs(), "3,2,10");
	response = { ok: true, status: 200, json: async () => ({ success: true }) };
	rowC.select.value = "1";
	await rowC.select.listeners.change();
	assert.strictEqual(jobs(), "2,3,10");
	rowA.select.value = "20";
	await rowA.select.listeners.change();
	assert.strictEqual(rowA.select.dataset.level, "20");
	assert.strictEqual(jobs(), "10,2,3");
	rowA.select.value = "";
	await rowA.select.listeners.change();
	assert.strictEqual(rowA.select.dataset.level, "");
	assert.strictEqual(jobs(), "2,3,10");

	buttons[2].listeners.click();
	assert.strictEqual(jobs(), "2,3,10");
	buttons[3].listeners.click();
	assert.strictEqual(jobs(), "3,2,10");
	buttons[3].listeners.click();
	assert.strictEqual(jobs(), "2,3,10");
	buttons[4].listeners.click();
	assert.strictEqual(jobs(), "2,3,10");
	buttons[5].listeners.click();
	assert.strictEqual(jobs(), "3,2,10");
	buttons[5].listeners.click();
	assert.strictEqual(jobs(), "2,3,10");

	rowB.noteButton.dataset.sid = "2";
	rowB.noteButton.listeners.click();
	assert.strictEqual(elements["notes-dialog"].open, true);
	assert.strictEqual(elements["notes-text"].value, "Zebra");
	elements["new-note"].value = "First";
	response = { ok: true, status: 200, json: async () => ({ success: true, notes: "[time] First\n\nZebra" }) };
	await elements["notes-form"].listeners.submit({ preventDefault() {} });
	assert.strictEqual(lastRequest.body.original, "Zebra");
	assert.strictEqual(elements["notes-dialog"].open, true);
	assert.strictEqual(elements["notes-text"].value, "[time] First\n\nZebra");
	assert.strictEqual(elements["notes-text"].readOnly, true);
	assert.strictEqual(elements["new-note"].readOnly, false);
	assert.strictEqual(elements["new-note"].value, "");
	assert.strictEqual(elements["notes-status"].textContent, "Saved");
	assert.strictEqual(jobs(), "3,2,10");

	elements["new-note"].value = "Second";
	response = { ok: false, status: 500, json: async () => ({ success: false, error: "failure" }) };
	await elements["notes-form"].listeners.submit({ preventDefault() {} });
	assert.strictEqual(elements["new-note"].value, "Second");
	assert.strictEqual(elements["notes-dialog"].open, true);
	assert.strictEqual(elements["notes-text"].readOnly, true);
	assert.strictEqual(elements["new-note"].readOnly, false);
	assert.match(elements["notes-error"].textContent, /failure/);
	response = { ok: true, status: 200, json: async () => ({ success: true, notes: "[time] Second\n\n[time] First\n\nZebra" }) };
	await elements["notes-form"].listeners.submit({ preventDefault() {} });
	assert.strictEqual(lastRequest.body.original, "[time] First\n\nZebra");
	assert.strictEqual(elements["notes-text"].value, "[time] Second\n\n[time] First\n\nZebra");
	assert.strictEqual(elements["new-note"].value, "");
	elements["new-note"].value = "Unsaved";
	elements["notes-close"].listeners.click();
	assert.strictEqual(elements["notes-dialog"].open, true);
	confirmDiscard = true;
	elements["notes-close"].listeners.click();
	assert.strictEqual(elements["notes-dialog"].open, false);

	rowA.noteButton.dataset.sid = "10";
	rowA.noteButton.listeners.click();
	assert(!rowA.noteButton.classes.has("has-notes"));
	elements["new-note"].value = "First note";
	response = { ok: false, status: 500, json: async () => ({ success: false, error: "failure" }) };
	await elements["notes-form"].listeners.submit({ preventDefault() {} });
	assert(!rowA.noteButton.classes.has("has-notes"));
	response = { ok: true, status: 200, json: async () => ({ success: true, notes: "[time] First note" }) };
	await elements["notes-form"].listeners.submit({ preventDefault() {} });
	assert(rowA.noteButton.classes.has("has-notes"));
	assert.strictEqual(rowA.noteButton.attributes["aria-label"], "Notes for job 10: notes exist");
	response = { ok: true, status: 200, json: async () => ({ success: true, notes: "  " }) };
	await elements["notes-form"].listeners.submit({ preventDefault() {} });
	assert(!rowA.noteButton.classes.has("has-notes"));
	assert.strictEqual(rowA.noteButton.attributes["aria-label"], "Notes for job 10: no notes");

	elements["linked-job-error"] = new Element();
	vm.runInNewContext(fs.readFileSync(path.join(__dirname, "..", "jobs", "static", "priority.js"), "utf8"), {
		document, fetch: async () => response,
		window: { location: { search: "?job=999" }, confirm: () => true }, URLSearchParams, console
	});
	assert.strictEqual(elements["linked-job-error"].hidden, false);
	assert.match(elements["linked-job-error"].textContent, /not available/);
	console.log("Priority UI selection, sorting, and notes save/close checks passed");
}
run().catch(error => { console.error(error); process.exitCode = 1; });

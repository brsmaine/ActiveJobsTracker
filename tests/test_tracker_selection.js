const assert = require("assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const listeners = {};
const tbody = {
	rows: [],
	addEventListener(name, callback) { listeners[name] = callback; },
	contains(row) { return this.rows.includes(row); },
	querySelectorAll() { return this.rows.filter(row => row.classes.has("row-selected")); }
};
function makeRow(sid) {
	const row = { dataset: { sid }, classes: new Set(), closest: () => tbody };
	row.classList = {
		add: name => row.classes.add(name),
		remove: name => row.classes.delete(name)
	};
	return row;
}
const first = makeRow("1");
const second = makeRow("2");
tbody.rows.push(first, second);
const document = {
	body: { dataset: {} },
	querySelector: selector => selector === "#jobs-table tbody" ? tbody : null,
	addEventListener() {}
};
const context = vm.createContext({ document, console });
vm.runInContext(fs.readFileSync(path.join(__dirname, "..", "jobs", "static", "app.js"), "utf8"), context);
vm.runInContext("initRowSelection()", context);

listeners.click({ target: { closest: () => first } });
assert(first.classes.has("row-selected"));
assert.strictEqual(vm.runInContext("selectedRowSid", context), "1");
listeners.focusin({ target: { closest: () => second } });
assert(!first.classes.has("row-selected"));
assert(second.classes.has("row-selected"));
assert.strictEqual(vm.runInContext("selectedRowSid", context), "2");
listeners.click({ target: { closest: () => null } });
assert(second.classes.has("row-selected"));
console.log("Active tracker click and focus selection checks passed");

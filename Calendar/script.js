// 简单苹果风格日历逻辑

const state = {
  today: new Date(),
  current: null, // 当前显示的月份（Date）
  selected: null, // 当前选中的日期（Date）
  view: "month", // month | week | day
  editingEventId: null,
};

// 一点示例事件数据（真实项目可以替换成接口数据），会与本地存储合并
let events = [
  {
    id: "e1",
    dateKey: "2025-12-16",
    title: "产品评审会议",
    time: "10:00–11:30",
    location: "线上 · Teams",
    category: "work",
    remark: "讨论下个版本的需求范围和排期",
  },
  {
    id: "e2",
    dateKey: "2025-12-16",
    title: "设计走查",
    time: "15:00–16:00",
    location: "会议室 A",
    category: "study",
    remark: "对齐首页改版的交互动效与组件规范",
  },
  {
    id: "e3",
    dateKey: "2025-12-18",
    title: "版本发布窗口",
    time: "全天",
    location: "",
    category: "work",
    remark: "观察线上指标，必要时快速回滚",
  },
];

const STORAGE_KEY = "appleStyleCalendarEvents";

const categoryConfig = {
  work: { label: "工作", pillClass: "event-pill-work", dotClass: "event-dot-work" },
  life: { label: "生活", pillClass: "event-pill-life", dotClass: "event-dot-life" },
  study: {
    label: "学习",
    pillClass: "event-pill-study",
    dotClass: "event-dot-study",
  },
  entertainment: {
    label: "娱乐",
    pillClass: "event-pill-entertainment",
    dotClass: "event-dot-entertainment",
  },
  social: {
    label: "社交",
    pillClass: "event-pill-social",
    dotClass: "event-dot-social",
  },
};

function formatDateKey(date) {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function isSameDay(a, b) {
  if (!a || !b) return false;
  return (
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate()
  );
}

function init() {
  const today = state.today;
  state.current = new Date(today.getFullYear(), today.getMonth(), 1);
  state.selected = new Date(today.getFullYear(), today.getMonth(), today.getDate());

  // 从本地存储恢复事件数据
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed)) {
        events = parsed;
      }
    }
  } catch (e) {
    console.warn("恢复本地事件数据失败：", e);
  }

  const prevMonthBtn = document.getElementById("prevMonthBtn");
  const nextMonthBtn = document.getElementById("nextMonthBtn");
  const todayButton = document.getElementById("todayButton");
  const addEventButton = document.getElementById("addEventButton");
  const viewMonthBtn = document.getElementById("viewMonthBtn");
  const viewWeekBtn = document.getElementById("viewWeekBtn");
  const viewDayBtn = document.getElementById("viewDayBtn");

  prevMonthBtn.addEventListener("click", () => changeMonth(-1));
  nextMonthBtn.addEventListener("click", () => changeMonth(1));
  todayButton.addEventListener("click", goToday);
  addEventButton.addEventListener("click", () => openEventModalForCreate());

  viewMonthBtn.addEventListener("click", () => changeView("month"));
  viewWeekBtn.addEventListener("click", () => changeView("week"));
  viewDayBtn.addEventListener("click", () => changeView("day"));

  initModal();

  render();
}

function changeMonth(delta) {
  const c = state.current;
  state.current = new Date(c.getFullYear(), c.getMonth() + delta, 1);
  render();
}

function goToday() {
  const t = state.today;
  state.current = new Date(t.getFullYear(), t.getMonth(), 1);
  state.selected = new Date(t.getFullYear(), t.getMonth(), t.getDate());
  render();
}

function changeView(view) {
  state.view = view;
  const buttons = document.querySelectorAll(".segmented-control .segment");
  buttons.forEach((btn) => {
    if (btn.dataset.view === view) {
      btn.classList.add("active");
    } else {
      btn.classList.remove("active");
    }
  });
  render();
}

function render() {
  renderMonthLabel();
  renderMiniCalendar();
  renderWeekdayHeaderHighlight();
  renderMonthGrid();
  renderDetailPanel();
}

function renderWeekdayHeaderHighlight() {
  const labels = document.querySelectorAll(".weekdays-row span");
  labels.forEach((el) => el.classList.remove("is-today"));

  if (state.view !== "day") return;

  const selected = state.selected || state.today;
  const weekday = selected.getDay(); // 0-6, 周日为0
  if (labels[weekday]) {
    labels[weekday].classList.add("is-today");
  }
}

function renderMonthLabel() {
  const monthLabel = document.getElementById("currentMonthLabel");
  const miniLabel = document.getElementById("miniMonthLabel");
  const formatter = new Intl.DateTimeFormat("zh-CN", {
    year: "numeric",
    month: "long",
  });
  const shortFormatter = new Intl.DateTimeFormat("zh-CN", {
    month: "long",
    year: "numeric",
  });
  monthLabel.textContent = formatter.format(state.current);
  miniLabel.textContent = shortFormatter.format(state.current);
}

function getMonthMatrix(baseDate) {
  const year = baseDate.getFullYear();
  const month = baseDate.getMonth();

  const firstOfMonth = new Date(year, month, 1);
  const firstWeekday = firstOfMonth.getDay(); // 0-6, 周日为 0
  const daysInMonth = new Date(year, month + 1, 0).getDate();

  const prevMonthDays = firstWeekday; // 需要从上个月补多少天
  const totalCells = 42; // 6 行 * 7 列
  const daysInPrevMonth = new Date(year, month, 0).getDate();

  const cells = [];

  // 上个月尾部
  for (let i = prevMonthDays; i > 0; i--) {
    const dayNum = daysInPrevMonth - i + 1;
    cells.push({
      date: new Date(year, month - 1, dayNum),
      inCurrentMonth: false,
    });
  }

  // 本月
  for (let i = 1; i <= daysInMonth; i++) {
    cells.push({
      date: new Date(year, month, i),
      inCurrentMonth: true,
    });
  }

  // 下个月开头
  let nextDay = 1;
  while (cells.length < totalCells) {
    cells.push({
      date: new Date(year, month + 1, nextDay),
      inCurrentMonth: false,
    });
    nextDay++;
  }

  return cells;
}

function renderMiniCalendar() {
  const grid = document.getElementById("miniCalendarGrid");
  grid.innerHTML = "";

  const cells = getMonthMatrix(state.current);

  cells.forEach((cell) => {
    const el = document.createElement("div");
    el.className = "mini-day";
    if (!cell.inCurrentMonth) el.classList.add("outside");

    if (isSameDay(cell.date, state.today)) {
      el.classList.add("today");
    }
    if (isSameDay(cell.date, state.selected)) {
      el.classList.add("selected");
    }

    el.textContent = cell.date.getDate();
    el.addEventListener("click", () => {
      state.selected = new Date(
        cell.date.getFullYear(),
        cell.date.getMonth(),
        cell.date.getDate()
      );
      state.current = new Date(
        cell.date.getFullYear(),
        cell.date.getMonth(),
        1
      );
      state.view = "month";
      render();
    });

    grid.appendChild(el);
  });
}

function renderMonthGrid() {
  const grid = document.getElementById("monthGrid");
  grid.innerHTML = "";

  grid.classList.remove("time-grid");

  if (state.view === "week" || state.view === "day") {
    renderTimeGrid();
    return;
  }

  const cells = getMonthMatrix(state.current);

  const today = state.today;
  const selected = state.selected;

  cells.forEach((cell) => {
    const wrapper = document.createElement("div");
    wrapper.className = "day-cell";
    if (isSameDay(cell.date, selected)) {
      wrapper.classList.add("selected");
    }

    const inner = document.createElement("div");
    inner.className = "day-cell-inner";

    const number = document.createElement("div");
    number.className = "day-number";
    if (!cell.inCurrentMonth) number.classList.add("outside");
    number.textContent = cell.date.getDate();

    if (isSameDay(cell.date, today)) {
      number.classList.add("today");
    }

    const eventsContainer = document.createElement("div");
    eventsContainer.className = "day-events";

    const key = formatDateKey(cell.date);
    const eventsForDay = events.filter((e) => e.dateKey === key);
    eventsForDay.slice(0, 3).forEach((event) => {
      const pill = document.createElement("div");
      const cat = categoryConfig[event.category] || categoryConfig.work;
      pill.className = `event-pill ${cat.pillClass}`;
      pill.textContent = event.title;
      eventsContainer.appendChild(pill);
    });

    wrapper.addEventListener("click", () => {
      state.selected = new Date(
        cell.date.getFullYear(),
        cell.date.getMonth(),
        cell.date.getDate()
      );
      render();
    });

    inner.appendChild(number);
    inner.appendChild(eventsContainer);
    wrapper.appendChild(inner);
    grid.appendChild(wrapper);
  });
}

// 8:00 - 22:00 时间轴
const START_MINUTES = 8 * 60;
const END_MINUTES = 22 * 60;
const TOTAL_MINUTES = END_MINUTES - START_MINUTES;

function parseEventTimeRange(str) {
  if (!str) {
    return { start: START_MINUTES, end: END_MINUTES };
  }
  const s = String(str).replace(/\s/g, "");
  if (s.includes("全天")) {
    return { start: START_MINUTES, end: END_MINUTES };
  }
  const match = s.match(/(\d{1,2}):(\d{2})[–-](\d{1,2}):(\d{2})/);
  if (!match) {
    return { start: START_MINUTES, end: END_MINUTES };
  }
  let sh = parseInt(match[1], 10);
  let sm = parseInt(match[2], 10);
  let eh = parseInt(match[3], 10);
  let em = parseInt(match[4], 10);
  let start = sh * 60 + sm;
  let end = eh * 60 + em;
  if (isNaN(start) || isNaN(end) || end <= start) {
    start = START_MINUTES;
    end = END_MINUTES;
  }
  return { start, end };
}

function renderTimeGrid() {
  const grid = document.getElementById("monthGrid");
  grid.classList.add("time-grid");

  const wrapper = document.createElement("div");
  wrapper.className = "time-grid-wrapper";

  // 左侧时间轴
  const axis = document.createElement("div");
  axis.className = "time-axis";
  for (let h = 8; h <= 22; h++) {
    const hourRow = document.createElement("div");
    hourRow.className = "time-axis-hour";
    const label = document.createElement("span");
    label.textContent = `${String(h).padStart(2, "0")}:00`;
    hourRow.appendChild(label);
    axis.appendChild(hourRow);
  }

  // 右侧天列
  const daysContainer = document.createElement("div");
  daysContainer.className = "time-days";

  let days = [];
  if (state.view === "week") {
    const base = state.selected || state.today;
    const start = new Date(base);
    start.setDate(base.getDate() - base.getDay()); // 周日起始
    for (let i = 0; i < 7; i++) {
      const d = new Date(start);
      d.setDate(start.getDate() + i);
      days.push(d);
    }
  } else {
    const base = state.selected || state.today;
    days.push(new Date(base));
  }

  days.forEach((day) => {
    const col = document.createElement("div");
    col.className = "time-day-column";

    // 背景小时线
    for (let i = 0; i <= 14; i++) {
      const line = document.createElement("div");
      line.className = "time-day-background-line";
      const topPercent = (i / 14) * 100;
      line.style.top = `${topPercent}%`;
      col.appendChild(line);
    }

    const key = formatDateKey(day);
    const eventsForDay = events.filter((e) => e.dateKey === key);

    eventsForDay.forEach((event) => {
      const { start, end } = parseEventTimeRange(event.time);
      const startClamped = Math.max(START_MINUTES, Math.min(END_MINUTES, start));
      const endClamped = Math.max(
        startClamped + 15,
        Math.min(END_MINUTES, end)
      );
      const topPercent =
        ((startClamped - START_MINUTES) / TOTAL_MINUTES) * 100;
      const heightPercent =
        ((endClamped - startClamped) / TOTAL_MINUTES) * 100;

      const block = document.createElement("div");
      block.className = "time-event";
      block.style.top = `${topPercent}%`;
      block.style.height = `${heightPercent}%`;

      const titleEl = document.createElement("div");
      titleEl.className = "time-event-title";
      titleEl.textContent = event.title;

      const metaEl = document.createElement("div");
      metaEl.className = "time-event-meta";
      const timeSpan = document.createElement("span");
      timeSpan.textContent = event.time || "全天";
      metaEl.appendChild(timeSpan);

      if (event.location) {
        const locSpan = document.createElement("span");
        locSpan.textContent = `· ${event.location}`;
        metaEl.appendChild(locSpan);
      }

      if (event.remark) {
        const remarkEl = document.createElement("div");
        remarkEl.className = "time-event-remark";
        remarkEl.textContent = event.remark;
        block.appendChild(remarkEl);
      }

      block.appendChild(titleEl);
      block.appendChild(metaEl);

      block.addEventListener("click", (e) => {
        e.stopPropagation();
        openEventModalForEdit(event.id);
      });

      col.appendChild(block);
    });

    daysContainer.appendChild(col);
  });

  wrapper.appendChild(axis);
  wrapper.appendChild(daysContainer);
  grid.appendChild(wrapper);
}

function renderDetailPanel() {
  const dateLabel = document.getElementById("detailDateLabel");
  const subLabel = document.getElementById("detailSubLabel");
  const list = document.getElementById("eventList");

  const selected = state.selected || state.today;
  const formatter = new Intl.DateTimeFormat("zh-CN", {
    month: "long",
    day: "numeric",
    weekday: "long",
  });
  dateLabel.textContent = formatter.format(selected);

  const isToday = isSameDay(selected, state.today);
  subLabel.textContent = isToday ? "今天" : "";

  const key = formatDateKey(selected);
  const eventsForDay = events.filter((e) => e.dateKey === key);

  list.innerHTML = "";

  if (eventsForDay.length === 0) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.innerHTML =
      "暂无事件<br/><span class=\"empty-state-sub\">可以在这里展示你自己的日程数据</span>";
    list.appendChild(empty);
    return;
  }

  eventsForDay.forEach((event) => {
    const item = document.createElement("div");
    item.className = "event-item";

    const title = document.createElement("div");
    title.className = "event-title";
    title.textContent = event.title;

    const meta = document.createElement("div");
    meta.className = "event-meta";

    const dot = document.createElement("span");
    const cfg = categoryConfig[event.category] || categoryConfig.work;
    dot.className = `event-dot ${cfg.dotClass}`;

    const time = document.createElement("span");
    time.className = "event-time";
    time.textContent = event.time || "全天";

    meta.appendChild(dot);
    meta.appendChild(time);

    if (event.location) {
      const location = document.createElement("span");
      location.className = "event-location";
      location.textContent = event.location;
      meta.appendChild(location);
    }

    item.appendChild(title);
    item.appendChild(meta);

    item.addEventListener("click", () => {
      openEventModalForEdit(event.id);
    });

    list.appendChild(item);
  });
}

// ---------- 弹窗：新增 / 编辑事件 ----------

function initModal() {
  const backdrop = document.getElementById("eventModalBackdrop");
  const closeBtn = document.getElementById("eventModalCloseBtn");
  const cancelBtn = document.getElementById("eventCancelBtn");
  const deleteBtn = document.getElementById("eventDeleteBtn");
  const form = document.getElementById("eventForm");

  closeBtn.addEventListener("click", closeModal);
  cancelBtn.addEventListener("click", closeModal);

  deleteBtn.addEventListener("click", () => {
    if (!state.editingEventId) {
      closeModal();
      return;
    }
    events = events.filter((e) => e.id !== state.editingEventId);
    persistEvents();
    state.editingEventId = null;
    closeModal();
    render();
  });

  backdrop.addEventListener("click", (e) => {
    if (e.target === backdrop) closeModal();
  });

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    saveEventFromForm();
  });
}

function openEventModalForCreate() {
  state.editingEventId = null;
  const selected = state.selected || state.today;
  const dateInput = document.getElementById("eventDateInput");
  const titleInput = document.getElementById("eventTitleInput");
  const timeInput = document.getElementById("eventTimeInput");
  const locationInput = document.getElementById("eventLocationInput");
  const categoryInput = document.getElementById("eventCategoryInput");
  const remarkInput = document.getElementById("eventRemarkInput");
  const deleteBtn = document.getElementById("eventDeleteBtn");
  const title = document.getElementById("eventModalTitle");

  const y = selected.getFullYear();
  const m = String(selected.getMonth() + 1).padStart(2, "0");
  const d = String(selected.getDate()).padStart(2, "0");
  dateInput.value = `${y}-${m}-${d}`;

  titleInput.value = "";
  timeInput.value = "";
  locationInput.value = "";
  categoryInput.value = "work";
  remarkInput.value = "";
  deleteBtn.style.visibility = "hidden";
  title.textContent = "新增事件";

  openModal();
}

function openEventModalForEdit(id) {
  const ev = events.find((e) => e.id === id);
  if (!ev) return;
  state.editingEventId = id;

  const dateInput = document.getElementById("eventDateInput");
  const titleInput = document.getElementById("eventTitleInput");
  const timeInput = document.getElementById("eventTimeInput");
  const locationInput = document.getElementById("eventLocationInput");
  const categoryInput = document.getElementById("eventCategoryInput");
  const remarkInput = document.getElementById("eventRemarkInput");
  const deleteBtn = document.getElementById("eventDeleteBtn");
  const title = document.getElementById("eventModalTitle");

  dateInput.value = ev.dateKey;
  titleInput.value = ev.title || "";
  timeInput.value = ev.time || "";
  locationInput.value = ev.location || "";
  categoryInput.value = ev.category || "work";
  remarkInput.value = ev.remark || "";
  deleteBtn.style.visibility = "visible";
  title.textContent = "编辑事件";

  openModal();
}

function openModal() {
  const backdrop = document.getElementById("eventModalBackdrop");
  backdrop.classList.add("open");
}

function closeModal() {
  const backdrop = document.getElementById("eventModalBackdrop");
  backdrop.classList.remove("open");
}

function saveEventFromForm() {
  const dateInput = document.getElementById("eventDateInput");
  const titleInput = document.getElementById("eventTitleInput");
  const timeInput = document.getElementById("eventTimeInput");
  const locationInput = document.getElementById("eventLocationInput");
  const categoryInput = document.getElementById("eventCategoryInput");
  const remarkInput = document.getElementById("eventRemarkInput");

  const dateKey = dateInput.value;
  const title = titleInput.value.trim();
  if (!dateKey || !title) return;

  const payload = {
    dateKey,
    title,
    time: timeInput.value.trim(),
    location: locationInput.value.trim(),
    category: categoryInput.value,
    remark: remarkInput.value.trim(),
  };

  if (state.editingEventId) {
    events = events.map((e) =>
      e.id === state.editingEventId ? { ...e, ...payload } : e
    );
  } else {
    const newId = `e_${Date.now()}`;
    events.push({ id: newId, ...payload });
  }

  persistEvents();

  // 更新选中日期到新事件日期
  const [y, m, d] = dateKey.split("-").map((v) => parseInt(v, 10));
  state.selected = new Date(y, m - 1, d);
  state.current = new Date(y, m - 1, 1);

  closeModal();
  render();
}

// 将当前事件列表写入本地存储
function persistEvents() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(events));
  } catch (e) {
    console.warn("写入本地事件数据失败：", e);
  }
}

document.addEventListener("DOMContentLoaded", init);



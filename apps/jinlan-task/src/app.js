const STORAGE_KEY = "jinlan-task-data-v1";

const sampleTasks = [
  { id: 1, title: "集团年度战略规划终稿", department: "战略发展部", owner: "张明", dueDate: "2026-12-31", status: "progress", description: "完成战略目标、重点项目及资源配置方案。" },
  { id: 2, title: "子公司财务审计材料", department: "财务部", owner: "李娜", dueDate: "2027-01-05", status: "todo", description: "整理审计所需财务报表与资产资料。" },
  { id: 3, title: "高管团队绩效评估", department: "人力资源部", owner: "王磊", dueDate: "2027-01-08", status: "progress", description: "完成高管述职评估与绩效结果复核。" },
  { id: 4, title: "集团办公系统上线准备", department: "集团办公室", owner: "陈敏", dueDate: "2027-01-12", status: "todo", description: "完成账号、权限、培训与上线公告。" },
  { id: 5, title: "重点项目月度复盘", department: "运营管理部", owner: "刘洋", dueDate: "2026-12-28", status: "done", description: "汇总项目进度、风险和下月重点工作。" },
  { id: 6, title: "供应商合规审查", department: "运营管理部", owner: "赵欣", dueDate: "2027-01-15", status: "progress", description: "完成重点供应商资质与合规材料复核。" },
  { id: 7, title: "董事会会议纪要发布", department: "集团办公室", owner: "孙悦", dueDate: "2026-12-30", status: "done", description: "提交会议纪要并完成内部归档。" }
];

let tasks = loadTasks();
let statusFilter = "all";

const statusMeta = {
  todo: { label: "待处理", icon: "○" },
  progress: { label: "进行中", icon: "◷" },
  done: { label: "已完成", icon: "✓" }
};

function loadTasks() {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    return saved ? JSON.parse(saved) : sampleTasks;
  } catch {
    return sampleTasks;
  }
}

function saveTasks() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(tasks));
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function formatMonthDay(dateString) {
  const date = new Date(`${dateString}T00:00:00`);
  if (Number.isNaN(date.getTime())) return { day: "--", month: "--" };
  return {
    day: String(date.getDate()).padStart(2, "0"),
    month: `${date.getMonth() + 1}月`
  };
}

function renderSummary() {
  const counts = {
    todo: tasks.filter((task) => task.status === "todo").length,
    progress: tasks.filter((task) => task.status === "progress").length,
    done: tasks.filter((task) => task.status === "done").length
  };
  const rate = tasks.length ? Math.round((counts.done / tasks.length) * 100) : 0;

  document.getElementById("summaryGrid").innerHTML = `
    <article class="summary-card todo"><div class="summary-icon">○</div><div><strong>${counts.todo}</strong><span>待处理任务</span></div></article>
    <article class="summary-card progress"><div class="summary-icon">◷</div><div><strong>${counts.progress}</strong><span>进行中任务</span></div></article>
    <article class="summary-card done"><div class="summary-icon">✓</div><div><strong>${counts.done}</strong><span>已完成任务</span></div></article>
    <article class="summary-card rate"><div class="summary-icon">▥</div><div><strong>${rate}%</strong><span>任务完成率</span></div></article>
  `;

  document.getElementById("completionRate").textContent = `${rate}%`;
  document.getElementById("progressRing").style.setProperty("--rate", `${rate * 3.6}deg`);
  document.getElementById("progressLegend").innerHTML = `
    <div class="legend-item"><strong>${counts.todo}</strong><span><i class="legend-dot" style="background:#5578aa"></i>待处理</span></div>
    <div class="legend-item"><strong>${counts.progress}</strong><span><i class="legend-dot" style="background:#df9b63"></i>进行中</span></div>
    <div class="legend-item"><strong>${counts.done}</strong><span><i class="legend-dot" style="background:#56a58a"></i>已完成</span></div>
  `;
}

function renderDeadlines() {
  const upcoming = [...tasks]
    .filter((task) => task.status !== "done")
    .sort((a, b) => a.dueDate.localeCompare(b.dueDate))
    .slice(0, 4);

  document.getElementById("deadlineList").innerHTML = upcoming.length
    ? upcoming.map((task) => {
        const date = formatMonthDay(task.dueDate);
        return `
          <div class="deadline-item">
            <div class="date-badge"><strong>${date.day}</strong><span>${date.month}</span></div>
            <div class="deadline-info">
              <strong>${escapeHtml(task.title)}</strong>
              <span>${escapeHtml(task.department)} · ${escapeHtml(task.owner)}</span>
            </div>
            <span class="status-pill ${task.status}">${statusMeta[task.status].label}</span>
          </div>
        `;
      }).join("")
    : '<div class="deadline-item"><div class="deadline-info"><strong>暂无待办任务</strong></div></div>';
}

function renderBoard() {
  const search = document.getElementById("taskSearch").value.trim().toLowerCase();
  const filtered = tasks.filter((task) => {
    const matchesStatus = statusFilter === "all" || task.status === statusFilter;
    const matchesSearch = !search ||
      task.title.toLowerCase().includes(search) ||
      task.owner.toLowered?.includes(search) ||
      task.owner.toLowerCase().includes(search);
    return matchesStatus && matchesSearch;
  });

  document.getElementById("kanbanBoard").innerHTML = Object.keys(statusMeta).map((status) => {
    const columnTasks = filtered.filter((task) => task.status === status);
    return `
      <section class="kanban-column">
        <div class="kanban-header">
          <h3>${statusMeta[status].icon} &nbsp;${statusMeta[status].label}</h3>
          <span class="kanban-count">${columnTasks.length}</span>
        </div>
        ${columnTasks.map((task) => {
          const date = formatMonthDay(task.dueDate);
          return `
            <article class="task-card">
              <h4>${escapeHtml(task.title)}</h4>
              <p>${escapeHtml(task.description || task.department)}</p>
              <div class="task-card-footer">
                <span class="owner-avatar" title="${escapeHtml(task.owner)}">${escapeHtml(task.owner.slice(0, 1))}</span>
                <span class="due-date">${date.month}${date.day}日</span>
              </div>
            </article>
          `;
        }).join("")}
      </section>
    `;
  }).join("");
}

function renderAll() {
  renderSummary();
  renderDeadlines();
  renderBoard();
}

function switchView(viewName) {
  const titles = {
    overview: "任务概览",
    board: "任务看板",
    members: "成员管理",
    reports: "统计报表"
  };
  document.querySelectorAll(".nav-item").forEach((item) => {
    item.classList.toggle("active", item.dataset.view === viewName);
  });
  document.querySelectorAll(".view").forEach((view) => view.classList.remove("active"));
  document.getElementById(`${viewName}View`).classList.add("active");
  document.getElementById("pageTitle").textContent = titles[viewName];
}

document.querySelectorAll(".nav-item").forEach((item) => {
  item.addEventListener("click", () => switchView(item.dataset.view));
});

document.querySelectorAll("[data-go-board]").forEach((button) => {
  button.addEventListener("click", () => switchView("board"));
});

document.querySelectorAll(".filter-button").forEach((button) => {
  button.addEventListener("click", () => {
    statusFilter = button.dataset.statusFilter;
    document.querySelectorAll(".filter-button").forEach((item) => item.classList.remove("active"));
    button.classList.add("active");
    renderBoard();
  });
});

document.getElementById("taskSearch").addEventListener("input", renderBoard);

const taskDialog = document.getElementById("taskDialog");
document.getElementById("newTaskButton").addEventListener("click", () => taskDialog.showModal());
document.getElementById("closeDialog").addEventListener("click", () => taskDialog.close());
document.getElementById("cancelDialog").addEventListener("click", () => taskDialog.close());

document.getElementById("taskForm").addEventListener("submit", (event) => {
  event.preventDefault();
  const form = new FormData(event.currentTarget);
  tasks.push({
    id: Date.now(),
    title: form.get("title").trim(),
    department: form.get("department"),
    owner: form.get("owner").trim(),
    dueDate: form.get("dueDate"),
    status: form.get("status"),
    description: form.get("description").trim()
  });
  saveTasks();
  event.currentTarget.reset();
  taskDialog.close();
  renderAll();
});

document.getElementById("minimizeWindow").addEventListener("click", () => window.jinlanDesktop?.minimize());
document.getElementById("maximizeWindow").addEventListener("click", () => window.jinlanDesktop?.maximize());
document.getElementById("closeWindow").addEventListener("click", () => window.jinlanDesktop?.close());

renderAll();

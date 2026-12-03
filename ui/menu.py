"""Tkinter desktop UI with auth, RBAC, soft-delete restore, sorting, pagination, and CSV."""

from __future__ import annotations

import logging
import threading
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import TypeVar

from config.logging_config import configure_logging
from models.audit import EmployeeAuditEntry
from models.exceptions import AppError
from models.user import AppUser, UserRole
from services.auth_service import AuthService
from services.employee_service import EmployeePage, EmployeeService, validate_employee_id

logger = logging.getLogger("employee_mgmt.ui")

_T = TypeVar("_T")
_DEFAULT_PAGE_SIZE = 25


class LoginDialog(tk.Toplevel):
    """Modal login (or first-time admin bootstrap) dialog."""

    def __init__(
        self,
        parent: tk.Tk,
        auth_service: AuthService,
        *,
        bootstrap_mode: bool = False,
    ) -> None:
        super().__init__(parent)
        self._auth = auth_service
        self._bootstrap_mode = bootstrap_mode
        self.authenticated_user: AppUser | None = None

        self.title("Create Initial Admin" if bootstrap_mode else "Sign In")
        self.resizable(False, False)
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self._on_cancel)

        self._username_var = tk.StringVar()
        self._password_var = tk.StringVar()
        self._confirm_var = tk.StringVar()
        self._error_var = tk.StringVar()

        frame = ttk.Frame(self, padding=16)
        frame.grid(row=0, column=0, sticky="nsew")

        header = (
            "No users exist yet. Create the initial administrator account:"
            if bootstrap_mode
            else "Sign in to Employee Management System"
        )
        ttk.Label(frame, text=header).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))

        ttk.Label(frame, text="Username").grid(row=1, column=0, sticky="w", pady=4)
        user_entry = ttk.Entry(frame, textvariable=self._username_var, width=28)
        user_entry.grid(row=1, column=1, sticky="ew", padx=(8, 0), pady=4)

        ttk.Label(frame, text="Password").grid(row=2, column=0, sticky="w", pady=4)
        pass_entry = ttk.Entry(frame, textvariable=self._password_var, show="*", width=28)
        pass_entry.grid(row=2, column=1, sticky="ew", padx=(8, 0), pady=4)

        next_row = 3
        if bootstrap_mode:
            ttk.Label(frame, text="Confirm Password").grid(row=3, column=0, sticky="w", pady=4)
            confirm_entry = ttk.Entry(frame, textvariable=self._confirm_var, show="*", width=28)
            confirm_entry.grid(row=3, column=1, sticky="ew", padx=(8, 0), pady=4)
            confirm_entry.bind("<Return>", lambda _e: self._on_submit())
            next_row = 4
        else:
            pass_entry.bind("<Return>", lambda _e: self._on_submit())

        ttk.Label(frame, textvariable=self._error_var, foreground="#b91c1c").grid(
            row=next_row, column=0, columnspan=2, sticky="w", pady=(4, 6)
        )

        btn_row = ttk.Frame(frame)
        btn_row.grid(row=next_row + 1, column=0, columnspan=2, sticky="e")
        ttk.Button(btn_row, text="Cancel", command=self._on_cancel).pack(side="left", padx=(0, 6))
        ttk.Button(
            btn_row,
            text="Create Admin" if bootstrap_mode else "Sign In",
            command=self._on_submit,
        ).pack(side="left")

        user_entry.focus_set()

    def _on_submit(self) -> None:
        username = self._username_var.get()
        password = self._password_var.get()
        try:
            if self._bootstrap_mode:
                if password != self._confirm_var.get():
                    self._error_var.set("Passwords do not match.")
                    return
                self.authenticated_user = self._auth.register_user(
                    username, password, UserRole.ADMIN
                )
            else:
                self.authenticated_user = self._auth.authenticate(username, password)
        except AppError as exc:
            self._error_var.set(str(exc))
            return
        except Exception as exc:  # noqa: BLE001
            logger.exception("Unexpected error during login", exc_info=exc)
            self._error_var.set("Unable to sign in. Check logs/app.log for details.")
            return

        self.destroy()

    def _on_cancel(self) -> None:
        self.authenticated_user = None
        self.destroy()


class ManageUsersDialog(tk.Toplevel):
    """Admin-only dialog to list, create, update roles/status, and reset user passwords."""

    def __init__(self, parent: tk.Tk, auth_service: AuthService, actor: AppUser) -> None:
        super().__init__(parent)
        self._auth = auth_service
        self._actor = actor
        self._selected_user_id: int | None = None

        self.title("Manage Application Users")
        self.geometry("660x440")
        self.grab_set()
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        self._new_user_var = tk.StringVar()
        self._new_pass_var = tk.StringVar()
        self._new_role_var = tk.StringVar(value=UserRole.EDITOR.value)
        self._edit_role_var = tk.StringVar(value=UserRole.VIEWER.value)
        self._edit_active_var = tk.BooleanVar(value=True)
        self._reset_pass_var = tk.StringVar()
        self._status_var = tk.StringVar()

        self._build_ui()
        self._reload_users()

    def _build_ui(self) -> None:
        list_frame = ttk.Frame(self, padding=10)
        list_frame.grid(row=0, column=0, sticky="nsew")
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)

        cols = ("Id", "Username", "Role", "Active")
        self._tree = ttk.Treeview(list_frame, columns=cols, show="headings", selectmode="browse")
        for col, width in [("Id", 60), ("Username", 220), ("Role", 120), ("Active", 100)]:
            self._tree.heading(col, text=col)
            self._tree.column(col, width=width, anchor="w")
        self._tree.bind("<<TreeviewSelect>>", self._on_select)

        sb = ttk.Scrollbar(list_frame, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=sb.set)
        self._tree.grid(row=0, column=0, sticky="nsew")
        sb.grid(row=0, column=1, sticky="ns")

        edit_frame = ttk.LabelFrame(self, text="Update Selected User", padding=10)
        edit_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 8))

        ttk.Label(edit_frame, text="Role").grid(row=0, column=0, sticky="w", padx=(0, 6))
        ttk.Combobox(
            edit_frame,
            textvariable=self._edit_role_var,
            values=[r.value for r in UserRole],
            state="readonly",
            width=12,
        ).grid(row=0, column=1, padx=(0, 12))
        ttk.Checkbutton(edit_frame, text="Active", variable=self._edit_active_var).grid(
            row=0, column=2, padx=(0, 12)
        )
        ttk.Button(edit_frame, text="Save Role / Status", command=self._update_selected).grid(
            row=0, column=3, padx=(0, 16)
        )

        ttk.Label(edit_frame, text="New Password").grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(edit_frame, textvariable=self._reset_pass_var, show="*", width=22).grid(
            row=1, column=1, columnspan=2, sticky="ew", pady=(8, 0), padx=(0, 12)
        )
        ttk.Button(edit_frame, text="Reset Password", command=self._reset_password).grid(
            row=1, column=3, sticky="w", pady=(8, 0)
        )

        create_frame = ttk.LabelFrame(self, text="Create New User", padding=10)
        create_frame.grid(row=2, column=0, sticky="ew", padx=10, pady=(0, 8))

        ttk.Label(create_frame, text="Username").grid(row=0, column=0, sticky="w")
        ttk.Entry(create_frame, textvariable=self._new_user_var, width=16).grid(
            row=0, column=1, padx=6
        )
        ttk.Label(create_frame, text="Password").grid(row=0, column=2, sticky="w")
        ttk.Entry(create_frame, textvariable=self._new_pass_var, show="*", width=16).grid(
            row=0, column=3, padx=6
        )
        ttk.Combobox(
            create_frame,
            textvariable=self._new_role_var,
            values=[r.value for r in UserRole],
            state="readonly",
            width=10,
        ).grid(row=0, column=4, padx=6)
        ttk.Button(create_frame, text="Create", command=self._create_user).grid(
            row=0, column=5, padx=(6, 0)
        )

        ttk.Label(self, textvariable=self._status_var, padding=(10, 0, 10, 8)).grid(
            row=3, column=0, sticky="w"
        )

    def _reload_users(self) -> None:
        try:
            users = self._auth.list_users(actor=self._actor)
        except AppError as exc:
            self._status_var.set(str(exc))
            return
        self._tree.delete(*self._tree.get_children())
        for usr in users:
            self._tree.insert(
                "",
                tk.END,
                values=(usr.id, usr.username, usr.role.value, "Yes" if usr.is_active else "No"),
            )

    def _on_select(self, _event: tk.Event[ttk.Treeview]) -> None:
        selected = self._tree.selection()
        if not selected:
            return
        values = self._tree.item(selected[0], "values")
        if isinstance(values, tuple) and len(values) == 4:
            self._selected_user_id = int(values[0])
            self._edit_role_var.set(str(values[2]))
            self._edit_active_var.set(str(values[3]) == "Yes")

    def _create_user(self) -> None:
        try:
            created = self._auth.register_user(
                self._new_user_var.get(),
                self._new_pass_var.get(),
                UserRole(self._new_role_var.get()),
                actor=self._actor,
            )
        except AppError as exc:
            self._status_var.set(str(exc))
            return
        self._new_user_var.set("")
        self._new_pass_var.set("")
        self._status_var.set(f"Created user '{created.username}' ({created.role.value}).")
        self._reload_users()

    def _update_selected(self) -> None:
        if self._selected_user_id is None:
            self._status_var.set("Select a user first.")
            return
        try:
            updated = self._auth.update_user(
                self._selected_user_id,
                UserRole(self._edit_role_var.get()),
                self._edit_active_var.get(),
                actor=self._actor,
            )
        except AppError as exc:
            self._status_var.set(str(exc))
            return
        self._status_var.set(
            f"Updated '{updated.username}' -> "
            f"role={updated.role.value}, active={updated.is_active}."
        )
        self._reload_users()

    def _reset_password(self) -> None:
        if self._selected_user_id is None:
            self._status_var.set("Select a user first.")
            return
        try:
            self._auth.reset_password(
                self._selected_user_id,
                self._reset_pass_var.get(),
                actor=self._actor,
            )
        except AppError as exc:
            self._status_var.set(str(exc))
            return
        self._reset_pass_var.set("")
        self._status_var.set("Password updated successfully.")


class DeletedEmployeesDialog(tk.Toplevel):
    """Modal dialog to view and restore soft-deleted employee records."""

    def __init__(
        self,
        parent: tk.Tk,
        service: EmployeeService,
        current_user: AppUser | None,
        on_restored: Callable[[], None],
    ) -> None:
        super().__init__(parent)
        self._service = service
        self._current_user = current_user
        self._on_restored = on_restored

        self.title("Deleted Employees")
        self.geometry("620x360")
        self.grab_set()
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        cols = ("Id", "Name", "Salary", "DeletedAt")
        self._tree = ttk.Treeview(self, columns=cols, show="headings", selectmode="browse")
        for col, width in [("Id", 70), ("Name", 220), ("Salary", 120), ("DeletedAt", 170)]:
            self._tree.heading(col, text=col)
            self._tree.column(col, width=width, anchor="w")

        sb = ttk.Scrollbar(self, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=sb.set)
        self._tree.grid(row=0, column=0, sticky="nsew", padx=(10, 0), pady=10)
        sb.grid(row=0, column=1, sticky="ns", padx=(0, 10), pady=10)

        btn_frame = ttk.Frame(self, padding=(10, 0, 10, 10))
        btn_frame.grid(row=1, column=0, columnspan=2, sticky="e")
        restore_btn = ttk.Button(
            btn_frame, text="Restore Selected", command=self._restore_selected
        )
        if current_user is not None and not current_user.role.can_write:
            restore_btn.configure(state="disabled")
        restore_btn.pack(side="left", padx=(0, 6))
        ttk.Button(btn_frame, text="Close", command=self.destroy).pack(side="left")

        self._load_deleted()

    def _load_deleted(self) -> None:
        self._tree.delete(*self._tree.get_children())
        try:
            deleted = self._service.list_deleted_employees()
        except AppError as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        for emp in deleted:
            ts = emp.deleted_at.strftime("%Y-%m-%d %H:%M:%S") if emp.deleted_at else "-"
            self._tree.insert(
                "",
                tk.END,
                values=(emp.id, emp.name, f"{emp.salary:.2f}", ts),
            )

    def _restore_selected(self) -> None:
        selected = self._tree.selection()
        if not selected:
            messagebox.showinfo("Restore", "Select a deleted employee first.", parent=self)
            return
        values = self._tree.item(selected[0], "values")
        if not isinstance(values, tuple) or not values:
            return
        emp_id = values[0]
        try:
            self._service.restore_employee(emp_id, current_user=self._current_user)
        except AppError as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        messagebox.showinfo("Restored", f"Restored employee ID {emp_id}.", parent=self)
        self._load_deleted()
        self._on_restored()


class AuditLogDialog(tk.Toplevel):
    """Read-only modal dialog displaying recent employee audit trail entries."""

    def __init__(self, parent: tk.Tk, entries: list[EmployeeAuditEntry]) -> None:
        super().__init__(parent)
        self.title("Employee Audit Trail")
        self.geometry("820x380")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        cols = ("AuditId", "EmployeeId", "Action", "Actor", "Old", "New", "ChangedAt")
        tree = ttk.Treeview(self, columns=cols, show="headings")
        for col, width in [
            ("AuditId", 70),
            ("EmployeeId", 85),
            ("Action", 75),
            ("Actor", 110),
            ("Old", 160),
            ("New", 160),
            ("ChangedAt", 145),
        ]:
            tree.heading(col, text=col)
            tree.column(col, width=width, anchor="w")

        scrollbar = ttk.Scrollbar(self, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.grid(row=0, column=0, sticky="nsew", padx=(10, 0), pady=10)
        scrollbar.grid(row=0, column=1, sticky="ns", padx=(0, 10), pady=10)

        for entry in entries:
            old_val = (
                f"{entry.old_name} ({entry.old_salary:.2f})"
                if entry.old_name is not None and entry.old_salary is not None
                else "-"
            )
            new_val = (
                f"{entry.new_name} ({entry.new_salary:.2f})"
                if entry.new_name is not None and entry.new_salary is not None
                else "-"
            )
            ts = entry.changed_at.strftime("%Y-%m-%d %H:%M:%S") if entry.changed_at else "-"
            tree.insert(
                "",
                tk.END,
                values=(
                    entry.audit_id,
                    entry.employee_id,
                    entry.action,
                    entry.actor_username,
                    old_val,
                    new_val,
                    ts,
                ),
            )


class EmployeeManagementUI:
    """Tkinter desktop view for managing employee records."""

    def __init__(
        self,
        root: tk.Tk,
        service: EmployeeService | None = None,
        *,
        auth_service: AuthService | None = None,
        current_user: AppUser | None = None,
        auto_load: bool = True,
    ) -> None:
        self.root = root
        self.service = service or EmployeeService()
        self.auth_service = auth_service
        self.current_user = current_user
        self._busy = False
        self._selected_version: int | None = None
        self._row_versions: dict[str, int] = {}

        self._current_page = 1
        self._total_pages = 1
        self._page_size = _DEFAULT_PAGE_SIZE
        self._sort_by = "id"
        self._sort_dir = "asc"

        self._write_buttons: list[ttk.Button] = []
        self._action_buttons: list[ttk.Button] = []

        self.root.title("Employee Management System")
        self.root.geometry("860x580")
        self.root.minsize(720, 480)

        self.id_var = tk.StringVar()
        self.name_var = tk.StringVar()
        self.salary_var = tk.StringVar()
        self.search_var = tk.StringVar()
        self.page_var = tk.StringVar(value="Page 1 of 1 (0 total)")
        self.status_var = tk.StringVar(value="Ready")

        self._build_widgets()
        self._apply_role_permissions()
        if auto_load:
            self.fetch_records()

    def _build_widgets(self) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(3, weight=1)

        header_frame = ttk.Frame(self.root, padding=(12, 8, 12, 0))
        header_frame.grid(row=0, column=0, sticky="ew")
        header_frame.columnconfigure(0, weight=1)

        user_label = (
            f"Signed in as: {self.current_user.username} ({self.current_user.role.value})"
            if self.current_user is not None
            else "Local single-user mode"
        )
        ttk.Label(header_frame, text=user_label).grid(row=0, column=0, sticky="w")

        header_actions = ttk.Frame(header_frame)
        header_actions.grid(row=0, column=1, sticky="e")

        btn_deleted = ttk.Button(
            header_actions, text="Deleted Records", command=self.open_deleted_dialog
        )
        btn_deleted.pack(side="left", padx=(0, 6))

        btn_audit = ttk.Button(header_actions, text="Audit Log", command=self.open_audit_log)
        btn_audit.pack(side="left", padx=(0, 6))

        btn_export = ttk.Button(header_actions, text="Export CSV", command=self.export_csv)
        btn_export.pack(side="left", padx=(0, 6))

        self._btn_users = ttk.Button(
            header_actions, text="Manage Users", command=self.open_manage_users_dialog
        )
        if (
            self.current_user is not None
            and self.current_user.role.can_manage_users
            and self.auth_service
        ):
            self._btn_users.pack(side="left")

        form_frame = ttk.LabelFrame(self.root, text="Employee Details", padding=12)
        form_frame.grid(row=1, column=0, sticky="ew", padx=12, pady=(8, 6))
        form_frame.columnconfigure(1, weight=1)

        ttk.Label(form_frame, text="Employee ID").grid(row=0, column=0, sticky="w", padx=6, pady=4)
        self.entry_id = ttk.Entry(form_frame, textvariable=self.id_var)
        self.entry_id.grid(row=0, column=1, sticky="ew", padx=6, pady=4)

        ttk.Label(form_frame, text="Name").grid(row=1, column=0, sticky="w", padx=6, pady=4)
        self.entry_name = ttk.Entry(form_frame, textvariable=self.name_var)
        self.entry_name.grid(row=1, column=1, sticky="ew", padx=6, pady=4)

        ttk.Label(form_frame, text="Salary").grid(row=2, column=0, sticky="w", padx=6, pady=4)
        self.entry_salary = ttk.Entry(form_frame, textvariable=self.salary_var)
        self.entry_salary.grid(row=2, column=1, sticky="ew", padx=6, pady=4)

        button_frame = ttk.Frame(form_frame)
        button_frame.grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))

        btn_add = ttk.Button(button_frame, text="Add Employee", command=self.add_employee)
        btn_update = ttk.Button(button_frame, text="Update Employee", command=self.update_employee)
        btn_delete = ttk.Button(button_frame, text="Delete Employee", command=self.delete_employee)
        btn_clear = ttk.Button(button_frame, text="Clear", command=self.clear_fields)

        btn_add.pack(side="left", padx=(0, 6))
        btn_update.pack(side="left", padx=(0, 6))
        btn_delete.pack(side="left", padx=(0, 6))
        btn_clear.pack(side="left")
        self._write_buttons = [btn_add, btn_update, btn_delete]

        search_frame = ttk.Frame(self.root, padding=(12, 4))
        search_frame.grid(row=2, column=0, sticky="ew")
        search_frame.columnconfigure(1, weight=1)

        ttk.Label(search_frame, text="Search (ID or Name)").grid(
            row=0, column=0, sticky="w", padx=(0, 6)
        )
        self.entry_search = ttk.Entry(search_frame, textvariable=self.search_var)
        self.entry_search.grid(row=0, column=1, sticky="ew", padx=(0, 6))
        self.entry_search.bind("<Return>", lambda _event: self._search_from_start())

        btn_search = ttk.Button(search_frame, text="Search", command=self._search_from_start)
        btn_reset = ttk.Button(search_frame, text="Show All", command=self.reset_search)
        btn_refresh = ttk.Button(search_frame, text="Refresh", command=self.fetch_records)

        btn_search.grid(row=0, column=2, padx=(0, 6))
        btn_reset.grid(row=0, column=3, padx=(0, 6))
        btn_refresh.grid(row=0, column=4)

        table_frame = ttk.Frame(self.root, padding=(12, 4))
        table_frame.grid(row=3, column=0, sticky="nsew")
        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)

        columns = ("Id", "Name", "Salary", "Version")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("Id", text="ID", command=lambda: self.toggle_sort("id"))
        self.tree.heading("Name", text="Name", command=lambda: self.toggle_sort("name"))
        self.tree.heading("Salary", text="Salary", command=lambda: self.toggle_sort("salary"))
        self.tree.heading("Version", text="Ver")
        self.tree.column("Id", width=85, anchor="center")
        self.tree.column("Name", width=380, anchor="w")
        self.tree.column("Salary", width=150, anchor="e")
        self.tree.column("Version", width=60, anchor="center")
        self.tree.bind("<<TreeviewSelect>>", self._on_row_select)

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

        paging_frame = ttk.Frame(self.root, padding=(12, 4))
        paging_frame.grid(row=4, column=0, sticky="ew")
        paging_frame.columnconfigure(1, weight=1)

        btn_prev = ttk.Button(paging_frame, text="Previous", command=self.prev_page)
        btn_next = ttk.Button(paging_frame, text="Next", command=self.next_page)
        btn_prev.grid(row=0, column=0, sticky="w")
        ttk.Label(paging_frame, textvariable=self.page_var, anchor="center").grid(
            row=0, column=1, sticky="ew"
        )
        btn_next.grid(row=0, column=2, sticky="e")

        self._action_buttons = [
            *self._write_buttons,
            btn_search,
            btn_reset,
            btn_refresh,
            btn_prev,
            btn_next,
            btn_deleted,
            btn_audit,
            btn_export,
        ]

        status_bar = ttk.Label(
            self.root,
            textvariable=self.status_var,
            relief="sunken",
            anchor="w",
            padding=(8, 4),
        )
        status_bar.grid(row=5, column=0, sticky="ew")

    def _apply_role_permissions(self) -> None:
        if self.current_user is not None and not self.current_user.role.can_write:
            for btn in self._write_buttons:
                btn.configure(state="disabled")

    def _set_busy(self, busy: bool, message: str) -> None:
        self._busy = busy
        self.status_var.set(message)
        state = "disabled" if busy else "normal"
        for btn in self._action_buttons:
            btn.configure(state=state)
        if not busy:
            self._apply_role_permissions()

    def _run_async(
        self,
        status_text: str,
        work: Callable[[], _T],
        on_success: Callable[[_T], object],
    ) -> None:
        if self._busy:
            return
        self._set_busy(True, status_text)

        def worker() -> None:
            try:
                result = work()
            except Exception as exc:  # noqa: BLE001 - marshaled safely to UI thread
                captured_exc = exc

                def dispatch_error() -> None:
                    self._handle_error(captured_exc)

                self.root.after(0, dispatch_error)
                return

            def dispatch_success() -> None:
                self._handle_success(result, on_success)

            self.root.after(0, dispatch_success)

        threading.Thread(target=worker, daemon=True).start()

    def _handle_success(self, result: _T, on_success: Callable[[_T], object]) -> None:
        self._set_busy(False, "Ready")
        on_success(result)

    def _handle_error(self, exc: Exception) -> None:
        self._set_busy(False, "Error")
        if isinstance(exc, AppError):
            logger.warning("Handled application error: %s", exc)
            messagebox.showerror("Error", str(exc))
            return

        logger.exception("Unexpected UI/application error", exc_info=exc)
        messagebox.showerror(
            "Unexpected Error",
            "An unexpected error occurred. See logs/app.log for technical details.",
        )

    def _on_row_select(self, _event: tk.Event[ttk.Treeview]) -> None:
        selected = self.tree.selection()
        if not selected:
            return
        item_id = selected[0]
        values = self.tree.item(item_id, "values")
        if isinstance(values, tuple) and len(values) >= 3:
            self.id_var.set(str(values[0]))
            self.name_var.set(str(values[1]))
            self.salary_var.set(str(values[2]))
            self._selected_version = self._row_versions.get(item_id)

    def _load_current_page(self) -> EmployeePage:
        return self.service.list_employees_page(
            search=self.search_var.get(),
            sort_by=self._sort_by,
            sort_dir=self._sort_dir,
            page=self._current_page,
            page_size=self._page_size,
        )

    def add_employee(self) -> None:
        raw_id = self.id_var.get()
        raw_name = self.name_var.get()
        raw_salary = self.salary_var.get()
        user = self.current_user

        def work() -> EmployeePage:
            self.service.add_employee(raw_id, raw_name, raw_salary, current_user=user)
            return self._load_current_page()

        def done(page_data: EmployeePage) -> None:
            self._populate_tree(page_data)
            self.clear_fields()
            messagebox.showinfo("Success", "Employee added successfully!")

        self._run_async("Adding employee...", work, done)

    def update_employee(self) -> None:
        raw_id = self.id_var.get()
        raw_name = self.name_var.get()
        raw_salary = self.salary_var.get()
        expected_version = self._selected_version
        user = self.current_user

        def work() -> EmployeePage:
            self.service.update_employee(
                raw_id,
                raw_name,
                raw_salary,
                expected_version=expected_version,
                current_user=user,
            )
            return self._load_current_page()

        def done(page_data: EmployeePage) -> None:
            self._populate_tree(page_data)
            self.clear_fields()
            messagebox.showinfo("Success", "Employee updated successfully!")

        self._run_async("Updating employee...", work, done)

    def delete_employee(self) -> None:
        raw_id = self.id_var.get().strip()
        try:
            employee_id = validate_employee_id(raw_id)
        except AppError as exc:
            messagebox.showerror("Error", str(exc))
            return

        confirmed = messagebox.askyesno(
            "Confirm Delete",
            f"Move employee ID {employee_id} to deleted records? "
            "(It can be restored later from Deleted Records.)",
        )
        if not confirmed:
            return

        expected_version = self._selected_version
        user = self.current_user

        def work() -> EmployeePage:
            self.service.delete_employee(
                employee_id,
                expected_version=expected_version,
                current_user=user,
            )
            return self._load_current_page()

        def done(page_data: EmployeePage) -> None:
            self._populate_tree(page_data)
            self.clear_fields()
            messagebox.showinfo("Success", "Employee moved to deleted records!")

        self._run_async("Deleting employee...", work, done)

    def fetch_records(self) -> None:
        self._run_async("Loading employees...", self._load_current_page, self._populate_tree)

    def _search_from_start(self) -> None:
        self._current_page = 1
        self.fetch_records()

    def reset_search(self) -> None:
        self.search_var.set("")
        self._current_page = 1
        self.fetch_records()

    def toggle_sort(self, column: str) -> None:
        if self._sort_by == column:
            self._sort_dir = "desc" if self._sort_dir == "asc" else "asc"
        else:
            self._sort_by = column
            self._sort_dir = "asc"
        self._current_page = 1
        self.fetch_records()

    def prev_page(self) -> None:
        if self._current_page > 1:
            self._current_page -= 1
            self.fetch_records()

    def next_page(self) -> None:
        if self._current_page < self._total_pages:
            self._current_page += 1
            self.fetch_records()

    def export_csv(self) -> None:
        target = filedialog.asksaveasfilename(
            parent=self.root,
            title="Export Employees to CSV",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not target:
            return

        output_path = Path(target)
        search = self.search_var.get()
        sort_by = self._sort_by
        sort_dir = self._sort_dir

        def work() -> int:
            return self.service.export_employees_csv(
                output_path,
                search=search,
                sort_by=sort_by,
                sort_dir=sort_dir,
            )

        def done(count: int) -> None:
            messagebox.showinfo(
                "Export Complete", f"Exported {count} record(s) to {output_path.name}."
            )

        self._run_async("Exporting CSV...", work, done)

    def open_audit_log(self) -> None:
        self._run_async(
            "Loading audit log...",
            lambda: self.service.list_audit_logs(limit=100),
            lambda entries: AuditLogDialog(self.root, entries),
        )

    def open_deleted_dialog(self) -> None:
        DeletedEmployeesDialog(self.root, self.service, self.current_user, self.fetch_records)

    def open_manage_users_dialog(self) -> None:
        if self.auth_service is not None and self.current_user is not None:
            ManageUsersDialog(self.root, self.auth_service, self.current_user)

    def _populate_tree(self, page_data: EmployeePage) -> None:
        self.tree.delete(*self.tree.get_children())
        self._row_versions.clear()
        self._current_page = page_data.page
        self._total_pages = page_data.total_pages

        for emp in page_data.items:
            item_id = self.tree.insert(
                "",
                tk.END,
                values=(emp.id, emp.name, f"{emp.salary:.2f}", emp.version),
            )
            self._row_versions[item_id] = emp.version

        self.page_var.set(
            f"Page {page_data.page} of {page_data.total_pages} ({page_data.total_count} total)"
        )
        self.status_var.set(
            f"Loaded {len(page_data.items)} record(s) | "
            f"Sorted by {self._sort_by} ({self._sort_dir})"
        )

    def clear_fields(self) -> None:
        self.id_var.set("")
        self.name_var.set("")
        self.salary_var.set("")
        self._selected_version = None
        for item in self.tree.selection():
            self.tree.selection_remove(item)
        self.status_var.set("Ready")


def run_menu(
    service: EmployeeService | None = None,
    auth_service: AuthService | None = None,
    *,
    require_auth: bool = True,
) -> None:
    """Launch the Employee Management System Tkinter window."""
    configure_logging()
    root = tk.Tk()
    resolved_auth = auth_service or AuthService()
    current_user: AppUser | None = None

    if require_auth:
        root.withdraw()
        try:
            bootstrap = not resolved_auth.has_any_users()
        except AppError as exc:
            logger.warning("Startup auth check failed: %s", exc)
            messagebox.showerror("Database Error", str(exc), parent=root)
            root.destroy()
            return

        dialog = LoginDialog(root, resolved_auth, bootstrap_mode=bootstrap)
        root.wait_window(dialog)
        if dialog.authenticated_user is None:
            root.destroy()
            return
        current_user = dialog.authenticated_user
        root.deiconify()

    EmployeeManagementUI(
        root,
        service=service,
        auth_service=resolved_auth,
        current_user=current_user,
    )
    root.mainloop()

"""Tema terang untuk seluruh antarmuka desktop."""
from tkinter import ttk

BG = '#f5f6f8'
SURFACE = '#ffffff'
TEXT = '#202733'
MUTED = '#667085'
BORDER = '#e1e5eb'
ACCENT = '#2854c5'


def apply_theme(root):
    root.configure(bg=BG)
    style = ttk.Style(root)
    style.theme_use('clam')
    style.configure('.', font=('Segoe UI', 10), background=SURFACE, foreground=TEXT)
    style.configure('TFrame', background=SURFACE)
    style.configure('Page.TFrame', background=BG)
    style.configure('Border.TFrame', background=SURFACE, bordercolor=BORDER, borderwidth=1, relief='solid')
    style.configure('TLabel', background=SURFACE, foreground=TEXT)
    style.configure('Title.TLabel', font=('Segoe UI', 19, 'bold'))
    style.configure('Heading.TLabel', font=('Segoe UI', 11, 'bold'))
    style.configure('Sub.TLabel', foreground=MUTED, font=('Segoe UI', 9))
    style.configure('Metric.TLabel', font=('Segoe UI', 19, 'bold'))
    style.configure('TButton', padding=(13, 8), background=SURFACE, foreground=TEXT,
                    bordercolor=BORDER, lightcolor=SURFACE, darkcolor=SURFACE,
                    borderwidth=1, relief='flat', focusthickness=0)
    style.map('TButton', background=[('disabled', '#fafbfc'), ('pressed', '#e9edf3'), ('active', '#f0f3f8')],
              foreground=[('disabled', '#a2aab6')], bordercolor=[('disabled', '#e9edf2'), ('focus', ACCENT)])
    style.configure('Primary.TButton', background=ACCENT, foreground='white', bordercolor=ACCENT)
    style.map('Primary.TButton', background=[('disabled', '#e5e9f0'), ('pressed', '#1e4098'), ('active', '#234bb3')],
              foreground=[('disabled', '#959faf'), ('!disabled', 'white')],
              bordercolor=[('disabled', '#e5e9f0'), ('!disabled', ACCENT)])
    style.configure('TCombobox', padding=(9, 7), fieldbackground=SURFACE, background=SURFACE,
                    bordercolor=BORDER, arrowcolor=MUTED, lightcolor=SURFACE, darkcolor=SURFACE)
    style.map('TCombobox', fieldbackground=[('readonly', SURFACE), ('disabled', '#f7f8fa')],
              foreground=[('disabled', '#a2aab6')], selectbackground=[('readonly', SURFACE)], selectforeground=[('readonly', TEXT)])
    style.configure('TNotebook', background=BG, borderwidth=0, tabmargins=(0, 0, 0, 0))
    style.configure('TNotebook.Tab', padding=(17, 10), background=BG, foreground=MUTED,
                    borderwidth=0, lightcolor=BG, darkcolor=BG, bordercolor=BG)
    style.map('TNotebook.Tab', background=[('selected', SURFACE), ('active', '#eceff4')],
              foreground=[('disabled', '#adb4bf'), ('selected', TEXT)],
              bordercolor=[('selected', SURFACE)], lightcolor=[('selected', SURFACE)], darkcolor=[('selected', SURFACE)])
    style.configure('Treeview', background=SURFACE, fieldbackground=SURFACE, foreground=TEXT,
                    rowheight=32, borderwidth=0, relief='flat', bordercolor=BORDER,
                    lightcolor=SURFACE, darkcolor=SURFACE)
    style.configure('Treeview.Heading', font=('Segoe UI', 9, 'bold'), background='#f7f8fa',
                    foreground=MUTED, padding=(9, 8), borderwidth=0, relief='flat')
    style.map('Treeview', background=[('selected', '#edf2fc')], foreground=[('selected', '#23469a')])
    style.map('Treeview.Heading', background=[('active', '#f0f3f8')])
    style.configure('Horizontal.TProgressbar', background=ACCENT, troughcolor='#e8ecf2',
                    borderwidth=0, thickness=3, lightcolor=ACCENT, darkcolor=ACCENT)
    style.configure('Vertical.TScrollbar', background='#d8dee7', troughcolor=SURFACE,
                    borderwidth=0, arrowsize=10, arrowcolor=MUTED)
    style.configure('Horizontal.TScrollbar', background='#d8dee7', troughcolor=SURFACE,
                    borderwidth=0, arrowsize=10, arrowcolor=MUTED)
    style.configure('TScale', background=SURFACE, troughcolor='#e5e9f0', borderwidth=0)
    return style

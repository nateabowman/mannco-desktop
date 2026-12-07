-- MANN CO. Lua integration; tiling remains Hyprland's default.
hl.config({ general = { gaps_in = 5, gaps_out = 10, border_size = 3,
    col = { active_border = 'rgba(a8894fff)', inactive_border = 'rgba(625849ff)' } },
    decoration = { rounding = 0, active_opacity = 1, inactive_opacity = 1,
        fullscreen_opacity = 1, dim_inactive = false,
        blur = { enabled = false },
        shadow = { enabled = true, range = 10, render_power = 3,
            color = 'rgba(302c2833)', color_inactive = 'rgba(302c281a)' } },
    group = { col = { border_active = 'rgba(a8894fff)', border_inactive = 'rgba(625849ff)',
        border_locked_active = 'rgba(85372eff)', border_locked_inactive = 'rgba(625849ff)' },
        groupbar = { col = { active = 'rgba(a8894fff)', inactive = 'rgba(625849ff)',
            locked_active = 'rgba(85372eff)', locked_inactive = 'rgba(625849ff)' } } },
    misc = { disable_hyprland_logo = true, disable_splash_rendering = true,
        background_color = 'rgba(efe4ceff)' } })
hl.layer_rule({ name = 'mannco-surfaces', match = { namespace = '^mannco-.*$' }, no_anim = true })
local ctl = (os.getenv('XDG_CONFIG_HOME') or (os.getenv('HOME') .. '/.config')) .. '/quickshell/mannco/scripts/mannctl '
local function bind(key, action, options)
    hl.unbind(key)
    hl.bind(key, hl.dsp.exec_cmd(ctl .. action), options or {})
end
bind('SUPER + Space', 'launcher')
bind('SUPER + X', 'settings')
bind('SUPER + Tab', 'overview')
bind('SUPER + L', 'lock')
bind('SUPER + Escape', 'session')
bind('SUPER + C', 'notifications')
bind('SUPER + B', 'work toggle')
bind('SUPER + SHIFT + C', 'caffeine')
bind('SUPER + V', 'clipboard')
bind('SUPER + period', 'emoji')
bind('Print', 'screenshot-full')
bind('SUPER + SHIFT + S', 'screenshot-region')
bind('XF86MonBrightnessUp', 'brightness-up', { locked = true, repeating = true })
bind('XF86MonBrightnessDown', 'brightness-down', { locked = true, repeating = true })
bind('XF86AudioPlay', 'media toggle', { locked = true })
bind('XF86AudioNext', 'media next', { locked = true })
bind('XF86AudioPrev', 'media previous', { locked = true })
bind('XF86AudioRaiseVolume', 'volume-up', { locked = true, repeating = true })
bind('XF86AudioLowerVolume', 'volume-down', { locked = true, repeating = true })
bind('XF86AudioMute', 'volume-mute', { locked = true })
bind('XF86AudioMicMute', 'mic-mute', { locked = true })

# Plugin to sample a function at discrete points
# Standard functions (TStdFunc): generates a TPointSeries from f(x) at x_i = t0 + i*Ts
# Parametric functions (TParFunc): generates a TPointSeries from (x(t), y(t)) at t_i = t0 + i*dt
import os
import math

# Import common module (automatically configures venv)
from common import (
    show_error, safe_color, Point, Graph, vcl,
    get_selected_function, get_function_info, sample_function
)

PluginName = "Function Sampler"
PluginVersion = "1.2"
PluginDescription = "Samples the selected standard or parametric function using a sampling period or a total point count."

# Output modes for parametric functions
OUT_CURVE = 0   # (x(t), y(t))
OUT_X_OF_T = 1  # (t, x(t))
OUT_Y_OF_T = 2  # (t, y(t))


def sample_function_dialog(Action):
    """Samples the selected function at discrete points (dialog interface)."""

    # Check that a TStdFunc or TParFunc is selected
    func, error_msg = get_selected_function(allow_parametric=True)

    if func is None:
        show_error(error_msg, "Function Sampler")
        return

    # Get function properties using helper from common
    try:
        func_info = get_function_info(func)
        func_text = func_info['text']
        kind = func_info['kind']
        x_text = func_info['x_text']
        y_text = func_info['y_text']
        x_from = func_info['x_from']
        x_to = func_info['x_to']
    except Exception:
        func_text = "unknown"
        kind = 'std'
        x_text = y_text = ""
        x_from = -10.0
        x_to = 10.0

    is_par = (kind == 'par')
    # Name of the sampling step, as shown in the dialog
    step_name = "dt" if is_par else "Ts"

    x_range = x_to - x_from
    # Suggest sampling period as 1% of the range
    suggested_ts = x_range / 100.0 if x_range > 0 else 0.1

    # Create configuration form
    Form = vcl.TForm(None)
    try:
        Form.Caption = "Function Sampler"
        Form.Width = 420
        Form.Position = "poScreenCenter"
        Form.BorderStyle = "bsDialog"

        labels = []  # Keep references

        # Help panel at top
        help_panel = vcl.TPanel(Form)
        help_panel.Parent = Form
        help_panel.Left = 10
        help_panel.Top = 10
        help_panel.Width = 390
        help_panel.Height = 55
        help_panel.BevelOuter = "bvLowered"
        help_panel.Color = 0xFFF8F0

        lbl_help_title = vcl.TLabel(help_panel)
        lbl_help_title.Parent = help_panel
        lbl_help_title.Caption = "Function Sampler"
        lbl_help_title.Left = 10
        lbl_help_title.Top = 8
        lbl_help_title.Font.Style = {"fsBold"}
        lbl_help_title.Font.Color = 0x804000
        labels.append(lbl_help_title)

        lbl_help = vcl.TLabel(help_panel)
        lbl_help.Parent = help_panel
        if is_par:
            lbl_help.Caption = "Generates: (xᵢ, yᵢ) = (x(tᵢ), y(tᵢ)),  tᵢ = t₀ + i·dt"
        else:
            lbl_help.Caption = "Generates: yᵢ = f(xᵢ),  xᵢ = t₀ + i·Ts"
        lbl_help.Left = 10
        lbl_help.Top = 28
        lbl_help.Font.Color = 0x804000
        labels.append(lbl_help)

        # Separator
        sep1 = vcl.TBevel(Form)
        sep1.Parent = Form
        sep1.Left = 10
        sep1.Top = 75
        sep1.Width = 390
        sep1.Height = 2
        sep1.Shape = "bsTopLine"

        # Function info section
        lbl_func = vcl.TLabel(Form)
        lbl_func.Parent = Form
        lbl_func.Caption = "Selected Function" + (" (parametric)" if is_par else "")
        lbl_func.Left = 10
        lbl_func.Top = 85
        lbl_func.Font.Style = {"fsBold"}
        labels.append(lbl_func)

        # Function equation display (two lines for parametric functions)
        y_cursor = 108
        if is_par:
            equation_lines = [f"x(t) = {x_text}", f"y(t) = {y_text}"]
        else:
            equation_lines = [f"f(x) = {func_text}"]

        for line in equation_lines:
            lbl_equation = vcl.TLabel(Form)
            lbl_equation.Parent = Form
            lbl_equation.Caption = line
            lbl_equation.Left = 20
            lbl_equation.Top = y_cursor
            lbl_equation.Font.Color = 0x0000AA
            labels.append(lbl_equation)
            y_cursor += 20

        # Function interval
        lbl_interval = vcl.TLabel(Form)
        lbl_interval.Parent = Form
        var_name = "t" if is_par else "x"
        lbl_interval.Caption = f"Interval: {var_name} ∈ [{x_from:.4g}, {x_to:.4g}]"
        lbl_interval.Left = 20
        lbl_interval.Top = y_cursor
        lbl_interval.Font.Color = 0x666666
        labels.append(lbl_interval)
        y_cursor += 27

        # Separator
        sep2 = vcl.TBevel(Form)
        sep2.Parent = Form
        sep2.Left = 10
        sep2.Top = y_cursor
        sep2.Width = 390
        sep2.Height = 2
        sep2.Shape = "bsTopLine"
        y_cursor += 10

        # Sampling parameters section
        lbl_params = vcl.TLabel(Form)
        lbl_params.Parent = Form
        lbl_params.Caption = "Sampling Parameters"
        lbl_params.Left = 10
        lbl_params.Top = y_cursor
        lbl_params.Font.Style = {"fsBold"}
        labels.append(lbl_params)
        y_cursor += 28

        # Sampling mode: period / interval
        rb_ts = vcl.TRadioButton(Form)
        rb_ts.Parent = Form
        rb_ts.Caption = f"Time Interval ({step_name}):" if is_par else "Sampling Period (Ts):"
        rb_ts.Left = 20
        rb_ts.Top = y_cursor + 3
        rb_ts.Width = 155
        rb_ts.Checked = True

        edit_ts = vcl.TEdit(Form)
        edit_ts.Parent = Form
        edit_ts.Left = 180
        edit_ts.Top = y_cursor
        edit_ts.Width = 80
        edit_ts.Text = f"{suggested_ts:.6g}"

        # Points count info label (aligned with the interval edit)
        lbl_count = vcl.TLabel(Form)
        lbl_count.Parent = Form
        lbl_count.Caption = ""
        lbl_count.Left = 280
        lbl_count.Top = y_cursor + 3
        lbl_count.Font.Color = 0x808080
        labels.append(lbl_count)
        y_cursor += 30

        # Sampling mode: exact total number of points (including both ends)
        rb_points = vcl.TRadioButton(Form)
        rb_points.Parent = Form
        rb_points.Caption = "Total Sample Points:"
        rb_points.Left = 20
        rb_points.Top = y_cursor + 3
        rb_points.Width = 155

        edit_points = vcl.TEdit(Form)
        edit_points.Parent = Form
        edit_points.Left = 180
        edit_points.Top = y_cursor
        edit_points.Width = 80
        edit_points.Text = "101"

        lbl_derived_ts = vcl.TLabel(Form)
        lbl_derived_ts.Parent = Form
        lbl_derived_ts.Caption = ""
        lbl_derived_ts.Left = 280
        lbl_derived_ts.Top = y_cursor + 3
        lbl_derived_ts.Font.Color = 0x808080
        labels.append(lbl_derived_ts)
        y_cursor += 30

        # Start time
        lbl_t0 = vcl.TLabel(Form)
        lbl_t0.Parent = Form
        lbl_t0.Caption = "Start Time (t₀):"
        lbl_t0.Left = 20
        lbl_t0.Top = y_cursor + 3
        labels.append(lbl_t0)

        edit_t0 = vcl.TEdit(Form)
        edit_t0.Parent = Form
        edit_t0.Left = 160
        edit_t0.Top = y_cursor
        edit_t0.Width = 80
        edit_t0.Text = f"{x_from:.6g}"
        y_cursor += 30

        # End time
        lbl_tf = vcl.TLabel(Form)
        lbl_tf.Parent = Form
        lbl_tf.Caption = "End Time (tf):"
        lbl_tf.Left = 20
        lbl_tf.Top = y_cursor + 3
        labels.append(lbl_tf)

        edit_tf = vcl.TEdit(Form)
        edit_tf.Parent = Form
        edit_tf.Left = 160
        edit_tf.Top = y_cursor
        edit_tf.Width = 80
        edit_tf.Text = f"{x_to:.6g}"
        y_cursor += 30

        def update_count(Sender):
            try:
                t0 = float(edit_t0.Text)
                tf = float(edit_tf.Text)
                if rb_ts.Checked:
                    ts = float(edit_ts.Text)
                    if ts > 0 and tf > t0:
                        count = int(math.floor((tf - t0) / ts + 1e-9)) + 1
                        lbl_count.Caption = f"≈ {count} points"
                    else:
                        lbl_count.Caption = "(invalid)"
                    lbl_derived_ts.Caption = ""
                else:
                    count = int(edit_points.Text)
                    lbl_count.Caption = ""
                    if count >= 2 and tf > t0:
                        derived_ts = (tf - t0) / (count - 1)
                        lbl_derived_ts.Caption = f"{step_name} = {derived_ts:.6g}"
                    else:
                        lbl_derived_ts.Caption = "(invalid)"
            except:
                if rb_ts.Checked:
                    lbl_count.Caption = "(error)"
                    lbl_derived_ts.Caption = ""
                else:
                    lbl_count.Caption = ""
                    lbl_derived_ts.Caption = "(error)"

        def update_sampling_mode(Sender):
            edit_ts.Enabled = rb_ts.Checked
            edit_points.Enabled = rb_points.Checked
            update_count(Sender)

        edit_ts.OnChange = update_count
        edit_points.OnChange = update_count
        edit_t0.OnChange = update_count
        edit_tf.OnChange = update_count
        rb_ts.OnClick = update_sampling_mode
        rb_points.OnClick = update_sampling_mode
        update_sampling_mode(None)  # Initial update

        # Output mode (parametric functions only)
        cb_output = None
        if is_par:
            lbl_output = vcl.TLabel(Form)
            lbl_output.Parent = Form
            lbl_output.Caption = "Output Series:"
            lbl_output.Left = 20
            lbl_output.Top = y_cursor + 3
            labels.append(lbl_output)

            cb_output = vcl.TComboBox(Form)
            cb_output.Parent = Form
            cb_output.Left = 160
            cb_output.Top = y_cursor
            cb_output.Width = 200
            cb_output.Style = "csDropDownList"
            cb_output.Items.Add("Curve (x(t), y(t))")
            cb_output.Items.Add("x(t) vs t")
            cb_output.Items.Add("y(t) vs t")
            cb_output.ItemIndex = OUT_CURVE
            y_cursor += 30

        # Color for new series
        lbl_color = vcl.TLabel(Form)
        lbl_color.Parent = Form
        lbl_color.Caption = "Series Color:"
        lbl_color.Left = 20
        lbl_color.Top = y_cursor + 3
        labels.append(lbl_color)

        cb_color = vcl.TColorBox(Form)
        cb_color.Parent = Form
        cb_color.Left = 160
        cb_color.Top = y_cursor
        cb_color.Width = 100
        cb_color.Selected = 0x0000FF  # Red by default
        y_cursor += 35

        # Separator before buttons
        sep3 = vcl.TBevel(Form)
        sep3.Parent = Form
        sep3.Left = 10
        sep3.Top = y_cursor
        sep3.Width = 390
        sep3.Height = 2
        sep3.Shape = "bsTopLine"
        y_cursor += 10

        # Buttons
        btn_ok = vcl.TButton(Form)
        btn_ok.Parent = Form
        btn_ok.Caption = "Sample"
        btn_ok.ModalResult = 1  # mrOk
        btn_ok.Default = True
        btn_ok.Left = 110
        btn_ok.Top = y_cursor
        btn_ok.Width = 100
        btn_ok.Height = 30

        btn_cancel = vcl.TButton(Form)
        btn_cancel.Parent = Form
        btn_cancel.Caption = "Cancel"
        btn_cancel.ModalResult = 2  # mrCancel
        btn_cancel.Cancel = True
        btn_cancel.Left = 220
        btn_cancel.Top = y_cursor
        btn_cancel.Width = 100
        btn_cancel.Height = 30

        Form.Height = y_cursor + 30 + 50  # buttons + caption/border margin

        # Show dialog
        if Form.ShowModal() == 1:
            try:
                # Get parameters from dialog
                t0 = float(edit_t0.Text)
                tf = float(edit_tf.Text)
                point_count = None

                if rb_points.Checked:
                    point_count = int(edit_points.Text)
                    if point_count < 2:
                        raise ValueError("Total sample points must be an integer greater than or equal to 2")
                    if tf <= t0:
                        raise ValueError("End time must be > Start time")
                    # Including both t0 and tf gives exactly point_count samples.
                    ts = (tf - t0) / (point_count - 1)
                else:
                    ts = float(edit_ts.Text)

                # Use the decoupled sampling function from common
                t_vals, sx_vals, sy_vals, errors = sample_function(func, ts, t0, tf)

                # Select what to plot
                out_mode = cb_output.ItemIndex if cb_output is not None else OUT_CURVE
                if out_mode == OUT_X_OF_T:
                    plot_x, plot_y = t_vals, sx_vals
                elif out_mode == OUT_Y_OF_T:
                    plot_x, plot_y = t_vals, sy_vals
                else:
                    plot_x, plot_y = sx_vals, sy_vals

                # Filter out NaN values
                valid_points = [(x, y) for x, y in zip(plot_x, plot_y)
                                if not (math.isnan(x) or math.isnan(y))]

                if not valid_points:
                    raise ValueError("No valid points could be generated. Check the function and interval.")

                # Create points
                points = [Point(x, y) for x, y in valid_points]

                # Get color
                color_val = safe_color(cb_color.Selected)

                # Create new series
                new_series = Graph.TPointSeries()
                new_series.PointType = Graph.ptCartesian
                new_series.Points = points

                # Build legend
                if is_par:
                    if out_mode == OUT_X_OF_T:
                        described = f"x(t) = {x_text}"
                    elif out_mode == OUT_Y_OF_T:
                        described = f"y(t) = {y_text}"
                    else:
                        described = f"({x_text}, {y_text})"
                    if point_count is not None:
                        legend_text = f"Sampled: {described} (N={point_count}, dt={ts:.4g})"
                    else:
                        legend_text = f"Sampled: {described} (dt={ts:.4g})"
                else:
                    if point_count is not None:
                        legend_text = f"Sampled: {func_text} (N={point_count}, Ts={ts:.4g})"
                    else:
                        legend_text = f"Sampled: {func_text} (Ts={ts:.4g})"
                new_series.LegendText = legend_text

                new_series.Size = 2  # Marker size
                new_series.Style = 0  # Circle marker style
                new_series.LineSize = 1
                new_series.ShowLabels = False

                new_series.FillColor = color_val
                new_series.FrameColor = color_val
                new_series.LineColor = color_val

                Graph.FunctionList.append(new_series)
                Graph.Update()

            except ValueError as e:
                show_error(f"Parameter error: {str(e)}", "Function Sampler")
            except Exception as e:
                show_error(f"Error sampling function: {str(e)}", "Function Sampler")
    finally:
        Form.Free()


# Create action for menu
FunctionSamplerAction = Graph.CreateAction(
    Caption="Function Sampler...",
    IconFile=os.path.join(os.path.dirname(__file__), "FunctionSampler_sm.png"),
    OnExecute=sample_function_dialog,
    Hint="Samples the selected standard or parametric function at discrete points.",
    ShortCut=""
)

# Add action to 'AWF Generators' submenu under 'Plugins'
Graph.AddActionToMainMenu(FunctionSamplerAction, TopMenu="Plugins", SubMenus=["Graphîa", "AWF Generators"]) # type: ignore

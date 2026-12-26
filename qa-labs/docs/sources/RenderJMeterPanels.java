import com.github.weisj.darklaf.LafManager;
import com.github.weisj.darklaf.theme.IntelliJTheme;
import org.apache.jmeter.reporters.ResultCollector;
import org.apache.jmeter.reporters.Summariser;
import org.apache.jmeter.util.JMeterUtils;
import org.apache.jmeter.visualizers.AxisGraph;
import org.apache.jmeter.visualizers.BarGraph;
import org.apache.jmeter.visualizers.StatGraphVisualizer;
import org.apache.jmeter.visualizers.SummaryReport;
import org.apache.jmeter.visualizers.gui.AbstractVisualizer;

import javax.imageio.ImageIO;
import javax.swing.*;
import javax.swing.table.TableCellRenderer;
import javax.swing.table.TableColumn;
import javax.swing.table.TableColumnModel;
import java.awt.*;
import java.awt.image.BufferedImage;
import java.io.File;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.List;
import java.util.Locale;

public class RenderJMeterPanels {

    private static final String JMETER_HOME =
            "C:\\Users\\Artemiy\\AppData\\Local\\Programs\\Apache\\apache-jmeter-5.6.3";

    private static Object getField(Object target, String name) throws Exception {
        Class<?> cls = target.getClass();
        while (cls != null) {
            try {
                Field f = cls.getDeclaredField(name);
                f.setAccessible(true);
                return f.get(target);
            } catch (NoSuchFieldException ignored) {
                cls = cls.getSuperclass();
            }
        }
        throw new NoSuchFieldException(name + " on " + target.getClass().getName());
    }

    private static void fitTableColumns(JTable table, int targetWidth, int labelMinWidth) {
        table.setAutoResizeMode(JTable.AUTO_RESIZE_OFF);
        TableColumnModel cm = table.getColumnModel();
        int n = cm.getColumnCount();
        int[] widths = new int[n];
        int sum = 0;

        for (int c = 0; c < n; c++) {
            TableColumn col = cm.getColumn(c);
            TableCellRenderer hr = col.getHeaderRenderer();
            if (hr == null) {
                hr = table.getTableHeader().getDefaultRenderer();
            }
            int prefW = hr.getTableCellRendererComponent(
                    table, col.getHeaderValue(), false, false, -1, c
            ).getPreferredSize().width + 18;
            for (int r = 0; r < table.getRowCount(); r++) {
                TableCellRenderer cr = table.getCellRenderer(r, c);
                int cw = cr.getTableCellRendererComponent(
                        table, table.getValueAt(r, c), false, false, r, c
                ).getPreferredSize().width + 18;
                if (cw > prefW) {
                    prefW = cw;
                }
            }
            if (c == 0 && prefW < labelMinWidth) {
                prefW = labelMinWidth;
            }
            widths[c] = prefW;
            sum += prefW;
        }

        // Распределяем оставшуюся ширину пропорционально, сохраняя label без обрезки
        int extra = targetWidth - sum;
        if (extra > 0 && n > 0) {
            int perCol = extra / n;
            int rem = extra % n;
            for (int c = 0; c < n; c++) {
                widths[c] += perCol + (c < rem ? 1 : 0);
            }
        }
        for (int c = 0; c < n; c++) {
            TableColumn col = cm.getColumn(c);
            col.setMinWidth(widths[c]);
            col.setPreferredWidth(widths[c]);
            col.setWidth(widths[c]);
        }
        table.doLayout();
    }

    private static void clearTextFieldsWithAbsolutePaths(Component comp, String relativeName) {
        if (comp instanceof JTextField) {
            JTextField tf = (JTextField) comp;
            String txt = tf.getText();
            if (txt != null && (txt.contains("\\") || txt.contains("/") || txt.contains(":"))
                    && txt.endsWith(".jtl")) {
                tf.setText(relativeName);
            }
        } else if (comp instanceof Container) {
            for (Component child : ((Container) comp).getComponents()) {
                clearTextFieldsWithAbsolutePaths(child, relativeName);
            }
        }
    }

    private static void setTableViewportTop(JTable table, int extraH) {
        Container p = table.getParent();
        if (p instanceof JViewport && p.getParent() instanceof JScrollPane) {
            JScrollPane sp = (JScrollPane) p.getParent();
            int headerH = table.getTableHeader() != null ? table.getTableHeader().getPreferredSize().height : 26;
            int rowH = Math.max(table.getRowHeight(), 22);
            int rowsH = Math.max(table.getRowCount(), 1) * rowH;
            int totalH = headerH + rowsH + extraH;
            sp.setPreferredSize(new Dimension(sp.getPreferredSize().width, totalH));
            sp.setMinimumSize(new Dimension(200, totalH));
            sp.setMaximumSize(new Dimension(4000, totalH + 10));
            sp.setVerticalScrollBarPolicy(ScrollPaneConstants.VERTICAL_SCROLLBAR_NEVER);
            sp.setHorizontalScrollBarPolicy(ScrollPaneConstants.HORIZONTAL_SCROLLBAR_NEVER);
            table.setPreferredScrollableViewportSize(new Dimension(table.getPreferredSize().width, rowsH + 2));
            ((JViewport) p).setViewPosition(new Point(0, 0));
        }
    }

    private static void loadJtl(AbstractVisualizer vis, String relativeJtl) throws Exception {
        ResultCollector rc = new ResultCollector((Summariser) null);
        rc.setFilename(relativeJtl);
        rc.setListener(vis);
        vis.configure(rc);
        vis.setFile(relativeJtl);
        rc.loadExistingFile();
    }

    private static void flushEvents(int waitMs) throws Exception {
        if (waitMs > 0) {
            Thread.sleep(waitMs);
        }
    }

    private static void renderSummarySplit(String relativeJtl, File outPng) throws Exception {
        final SummaryReport[] holder = new SummaryReport[1];
        final JFrame[] frameHolder = new JFrame[1];
        final int width = 1180;
        final int height = 268;

        SwingUtilities.invokeAndWait(() -> {
            try {
                SummaryReport panel = new SummaryReport();
                JFrame frame = new JFrame();
                frame.setUndecorated(true);
                frame.setLayout(new BorderLayout());
                frame.getContentPane().add(panel, BorderLayout.CENTER);
                frame.setSize(width, height);
                frame.addNotify();
                loadJtl(panel, relativeJtl);
                holder[0] = panel;
                frameHolder[0] = frame;
            } catch (Exception e) {
                throw new RuntimeException(e);
            }
        });

        // Даём сработать Swing Timer SummaryReport (REFRESH_PERIOD = 500 мс) вне EDT
        Thread.sleep(900);

        SwingUtilities.invokeAndWait(() -> {
            try {
                SummaryReport panel = holder[0];
                JFrame frame = frameHolder[0];
                JTable table = (JTable) getField(panel, "myJTable");
                fitTableColumns(table, width - 26, 175);
                setTableViewportTop(table, 10);
                clearTextFieldsWithAbsolutePaths(panel, relativeJtl);

                frame.validate();
                panel.doLayout();
                panel.validate();
                Container p = table.getParent();
                if (p instanceof JViewport) {
                    ((JViewport) p).setViewPosition(new Point(0, 0));
                }
                table.scrollRectToVisible(new Rectangle(0, 0, 10, 10));
                panel.repaint();

                BufferedImage img = new BufferedImage(width, height, BufferedImage.TYPE_INT_RGB);
                Graphics2D g2 = img.createGraphics();
                g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
                g2.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING, RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
                g2.setColor(Color.WHITE);
                g2.fillRect(0, 0, width, height);
                panel.printAll(g2);
                g2.dispose();
                frame.dispose();

                ImageIO.write(img, "PNG", outPng);
                System.out.println("SAVED: " + outPng.getName() + " " + img.getWidth() + "x" + img.getHeight()
                        + " rows=" + table.getRowCount());
                for (int r = 0; r < table.getRowCount(); r++) {
                    StringBuilder sb = new StringBuilder("  ROW " + r + ": ");
                    for (int c = 0; c < table.getColumnCount(); c++) {
                        if (c > 0) sb.append(" | ");
                        sb.append(table.getColumnName(c)).append("=").append(table.getValueAt(r, c));
                    }
                    System.out.println(sb);
                }
            } catch (Exception e) {
                throw new RuntimeException(e);
            }
        });
    }

    @SuppressWarnings("unchecked")
    private static void renderAggregateGraph(String relativeJtl, File outPng) throws Exception {
        StatGraphVisualizer panel = new StatGraphVisualizer();
        JFrame frame = new JFrame();
        frame.setUndecorated(true);
        frame.setLayout(new BorderLayout());
        frame.getContentPane().add(panel, BorderLayout.CENTER);
        int width = 1220;
        int height = 655;
        frame.setSize(width, height);
        frame.addNotify();

        loadJtl(panel, relativeJtl);

        JTable table = (JTable) getField(panel, "myJTable");
        fitTableColumns(table, width - 26, 175);
        setTableViewportTop(table, 8);

        // Выбор столбцов: Average (0), Median (1), 90% Line (2), Max (6)
        List<BarGraph> eltList = (List<BarGraph>) getField(panel, "eltList");
        for (int i = 0; i < eltList.size(); i++) {
            eltList.get(i).getChkBox().setSelected(i == 0 || i == 1 || i == 2 || i == 6);
        }

        // Увеличиваем лимит длины подписи по оси X, чтобы метки не усекались
        Object maxLen = getField(panel, "maxLengthXAxisLabel");
        maxLen.getClass().getMethod("setText", String.class).invoke(maxLen, "32");

        // Горизонтальные подписи значений на столбцах
        JCheckBox vert = (JCheckBox) getField(panel, "valueLabelsVertical");
        vert.setSelected(false);

        // Размеры графика на всю ширину панели
        JCheckBox dyn = (JCheckBox) getField(panel, "dynamicGraphSize");
        dyn.setSelected(false);
        Object gw = getField(panel, "graphWidth");
        Object gh = getField(panel, "graphHeight");
        gw.getClass().getMethod("setText", String.class).invoke(gw, String.valueOf(width - 28));
        gh.getClass().getMethod("setText", String.class).invoke(gh, "355");

        // Переключение нижнего JTabbedPane на вкладку Graph
        JTabbedPane tabbed = (JTabbedPane) getField(panel, "tabbedGraph");
        int graphIdx = -1;
        for (int i = 0; i < tabbed.getTabCount(); i++) {
            if (tabbed.getTitleAt(i).toLowerCase(Locale.ROOT).contains("graph")) {
                graphIdx = i;
                break;
            }
        }
        if (graphIdx < 0 && tabbed.getTabCount() > 1) {
            graphIdx = 1;
        }
        if (graphIdx >= 0) {
            tabbed.setSelectedIndex(graphIdx);
        }

        // Компактная высота верхней таблицы в JSplitPane
        JSplitPane spane = (JSplitPane) getField(panel, "spane");
        spane.setDividerLocation(102);

        clearTextFieldsWithAbsolutePaths(panel, relativeJtl);
        frame.validate();
        panel.doLayout();
        panel.validate();

        // Пересчёт и отрисовка AxisGraph
        panel.makeGraph();
        AxisGraph gp = (AxisGraph) getField(panel, "graphPanel");
        gp.setPreferredSize(new Dimension(width - 28, 355));
        gp.setSize(new Dimension(width - 28, 355));
        gp.setMaxLength(32);
        gp.setValueOrientation(false);
        frame.validate();
        panel.validate();
        Container p = table.getParent();
        if (p instanceof JViewport) {
            ((JViewport) p).setViewPosition(new Point(0, 0));
        }
        gp.revalidate();
        gp.repaint();
        panel.repaint();

        BufferedImage img = new BufferedImage(width, height, BufferedImage.TYPE_INT_RGB);
        Graphics2D g2 = img.createGraphics();
        g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
        g2.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING, RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
        g2.setColor(Color.WHITE);
        g2.fillRect(0, 0, width, height);
        panel.printAll(g2);
        g2.dispose();
        frame.dispose();

        ImageIO.write(img, "PNG", outPng);
        System.out.println("SAVED: " + outPng.getName() + " " + img.getWidth() + "x" + img.getHeight()
                + " rows=" + table.getRowCount() + " graphTab=" + (graphIdx >= 0 ? tabbed.getTitleAt(graphIdx) : "N/A"));
        for (int r = 0; r < table.getRowCount(); r++) {
            StringBuilder sb = new StringBuilder("  ROW " + r + ": ");
            for (int c = 0; c < table.getColumnCount(); c++) {
                if (c > 0) sb.append(" | ");
                sb.append(table.getColumnName(c)).append("=").append(table.getValueAt(r, c));
            }
            System.out.println(sb);
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 3) {
            throw new IllegalArgumentException("Usage: RenderJMeterPanels <outAssetsDir> <baseJtlName> <compareJtlName>");
        }
        File outDir = new File(args[0]);
        String baseJtl = args[1];
        String compareJtl = args[2];

        Locale.setDefault(Locale.US);
        JMeterUtils.setJMeterHome(JMETER_HOME);
        JMeterUtils.loadJMeterProperties(JMETER_HOME + "\\bin\\jmeter.properties");
        JMeterUtils.initLocale();

        SwingUtilities.invokeAndWait(() -> {
            try {
                LafManager.install(new IntelliJTheme());
            } catch (Exception e) {
                throw new RuntimeException(e);
            }
        });
        flushEvents(150);

        renderSummarySplit(baseJtl, new File(outDir, "lab7_jmeter_summary_base.png"));

        SwingUtilities.invokeAndWait(() -> {
            try {
                renderAggregateGraph(compareJtl, new File(outDir, "lab7_jmeter_aggregate_compare.png"));
            } catch (Exception e) {
                throw new RuntimeException(e);
            }
        });
        System.exit(0);
    }
}

package com.autoclick;

import net.sourceforge.tess4j.ITesseract;
import net.sourceforge.tess4j.Tesseract;
import net.sourceforge.tess4j.TesseractException;

import javax.imageio.ImageIO;
import javax.swing.*;
import java.awt.*;
import java.awt.event.ActionEvent;
import java.awt.event.InputEvent;
import java.awt.image.BufferedImage;
import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

public class AutoClicker extends JFrame {
    private JTextArea logArea;
    private JButton setLikePosBtn;
    private JButton setNameTopBtn;
    private JButton setNameBottomBtn;
    private JButton startBtn;
    private JButton stopBtn;
    private JCheckBox useOcrCheck;
    private JTextField tesseractPathField;
    private JTextField delayField;
    private JTextField scrollField;
    private JTextArea whitelistArea;
    private JTextArea blacklistArea;

    private Point likePos = null;
    private Point nameTop = null;
    private Point nameBottom = null;

    private volatile boolean running = false;
    private Robot robot;
    private Thread worker;

    public AutoClicker() throws AWTException {
        super("WeChat Moments Auto Liker");
        robot = new Robot();
        initUI();
        setSize(700, 600);
        setLocationRelativeTo(null);
        setDefaultCloseOperation(EXIT_ON_CLOSE);
    }

    private void initUI() {
        JPanel main = new JPanel(new BorderLayout());

        JPanel top = new JPanel();
        setLikePosBtn = new JButton("记录 点赞 坐标");
        setNameTopBtn = new JButton("记录 名字 区域(左上)");
        setNameBottomBtn = new JButton("记录 名字 区域(右下)");
        top.add(setLikePosBtn);
        top.add(setNameTopBtn);
        top.add(setNameBottomBtn);

        setLikePosBtn.addActionListener(this::onSetLikePos);
        setNameTopBtn.addActionListener(this::onSetNameTop);
        setNameBottomBtn.addActionListener(this::onSetNameBottom);

        main.add(top, BorderLayout.NORTH);

        JPanel center = new JPanel(new GridLayout(1, 3));

        JPanel cfg = new JPanel(new GridLayout(8,1));
        cfg.setBorder(BorderFactory.createTitledBorder("设置"));
        cfg.add(new JLabel("每次动作延迟(ms):"));
        delayField = new JTextField("1500");
        cfg.add(delayField);
        cfg.add(new JLabel("滚动步数(鼠标滚轮):"));
        scrollField = new JTextField("5");
        cfg.add(scrollField);
        useOcrCheck = new JCheckBox("启用 OCR (需要安装 Tesseract)");
        cfg.add(useOcrCheck);
        cfg.add(new JLabel("Tesseract 可执行文件路径(可选):"));
        tesseractPathField = new JTextField("");
        cfg.add(tesseractPathField);

        center.add(cfg);

        JPanel lists = new JPanel(new GridLayout(2,1));
        lists.setBorder(BorderFactory.createTitledBorder("名单"));
        whitelistArea = new JTextArea();
        blacklistArea = new JTextArea();
        lists.add(new JScrollPane(whitelistArea));
        lists.add(new JScrollPane(blacklistArea));
        center.add(lists);

        JPanel control = new JPanel(new BorderLayout());
        JPanel ctBtns = new JPanel();
        startBtn = new JButton("开始");
        stopBtn = new JButton("停止");
        ctBtns.add(startBtn);
        ctBtns.add(stopBtn);
        control.add(ctBtns, BorderLayout.NORTH);
        logArea = new JTextArea();
        logArea.setEditable(false);
        control.add(new JScrollPane(logArea), BorderLayout.CENTER);
        center.add(control);

        main.add(center, BorderLayout.CENTER);

        add(main);

        startBtn.addActionListener(e -> start());
        stopBtn.addActionListener(e -> stop());
    }

    private void onSetLikePos(ActionEvent e) {
        appendLog("请在 3 秒内将鼠标移动到点赞按钮上...");
        delayAndCapturePos(pos -> {
            likePos = pos;
            appendLog("记录 点赞 坐标: " + pos.x + "," + pos.y);
        });
    }

    private void onSetNameTop(ActionEvent e) {
        appendLog("请在 3 秒内将鼠标移动到名字区域左上角...");
        delayAndCapturePos(pos -> {
            nameTop = pos;
            appendLog("记录 名字 区域 左上: " + pos.x + "," + pos.y);
        });
    }

    private void onSetNameBottom(ActionEvent e) {
        appendLog("请在 3 秒内将鼠标移动到名字区域右下角...");
        delayAndCapturePos(pos -> {
            nameBottom = pos;
            appendLog("记录 名字 区域 右下: " + pos.x + "," + pos.y);
        });
    }

    private void delayAndCapturePos(java.util.function.Consumer<Point> callback) {
        new Thread(() -> {
            try {
                Thread.sleep(3000);
                Point p = MouseInfo.getPointerInfo().getLocation();
                SwingUtilities.invokeLater(() -> callback.accept(p));
            } catch (InterruptedException ex) {
                // ignore
            }
        }).start();
    }

    private void start() {
        if (likePos == null) {
            appendLog("请先记录 点赞 坐标。");
            return;
        }
        running = true;
        worker = new Thread(this::runLoop);
        worker.start();
        appendLog("开始自动点赞...");
    }

    private void stop() {
        running = false;
        appendLog("停止中，等待线程退出...");
        if (worker != null) {
            try {
                worker.join(2000);
            } catch (InterruptedException ex) {
                // ignore
            }
        }
        appendLog("已停止。");
    }

    private void runLoop() {
        ITesseract tesseract = null;
        if (useOcrCheck.isSelected()) {
            try {
                tesseract = new Tesseract();
                String tPath = tesseractPathField.getText().trim();
                if (!tPath.isEmpty()) {
                    tesseract.setTessVariable("TESSDATA_PREFIX", tPath);
                }
            } catch (Throwable ex) {
                appendLog("无法初始化 Tesseract: " + ex.getMessage());
                tesseract = null;
            }
        }

        int delayMs = 1500;
        int scroll = 5;
        try {
            delayMs = Integer.parseInt(delayField.getText().trim());
        } catch (Exception ignored) {}
        try {
            scroll = Integer.parseInt(scrollField.getText().trim());
        } catch (Exception ignored) {}

        List<String> whitelist = readLines(whitelistArea.getText());
        List<String> blacklist = readLines(blacklistArea.getText());

        while (running) {
            try {
                boolean shouldClick = true;

                if (nameTop != null && nameBottom != null && useOcrCheck.isSelected() && tesseract != null) {
                    Rectangle rect = rectFromPoints(nameTop, nameBottom);
                    BufferedImage img = robot.createScreenCapture(rect);
                    String text = null;
                    try {
                        text = tesseract.doOCR(img);
                        if (text != null) text = text.trim();
                    } catch (TesseractException te) {
                        appendLog("OCR 识别失败: " + te.getMessage());
                    }
                    appendLog("识别到文本: " + (text==null?"(空)":text));

                    if (text != null) {
                        boolean inWhitelist = whitelist.isEmpty() ? true : containsAny(text, whitelist);
                        boolean inBlacklist = containsAny(text, blacklist);
                        if (!inWhitelist) {
                            shouldClick = false;
                            appendLog("不在白名单，跳过。文本=" + text);
                        }
                        if (inBlacklist) {
                            shouldClick = false;
                            appendLog("在黑名单，跳过。文本=" + text);
                        }
                    }
                }

                if (shouldClick) {
                    clickPoint(likePos);
                    appendLog("已点击 点赞 按钮: " + likePos.x + "," + likePos.y);
                }

                Thread.sleep(delayMs);
                robot.mouseWheel(scroll);
                Thread.sleep(500);
            } catch (Exception ex) {
                appendLog("运行错误: " + ex.getMessage());
            }
        }
    }

    private Rectangle rectFromPoints(Point a, Point b) {
        int x = Math.min(a.x, b.x);
        int y = Math.min(a.y, b.y);
        int w = Math.abs(a.x - b.x);
        int h = Math.abs(a.y - b.y);
        if (w == 0) w = 50;
        if (h == 0) h = 20;
        return new Rectangle(x, y, w, h);
    }

    private boolean containsAny(String text, List<String> patterns) {
        String lower = text.toLowerCase();
        for (String p : patterns) {
            if (p.trim().isEmpty()) continue;
            if (lower.contains(p.toLowerCase().trim())) return true;
        }
        return false;
    }

    private List<String> readLines(String s) {
        List<String> out = new ArrayList<>();
        if (s == null || s.isEmpty()) return out;
        String[] lines = s.split("\\r?\\n");
        for (String l : lines) {
            if (!l.trim().isEmpty()) out.add(l.trim());
        }
        return out;
    }

    private void clickPoint(Point p) throws InterruptedException {
        robot.mouseMove(p.x, p.y);
        robot.delay(100);
        robot.mousePress(InputEvent.BUTTON1_DOWN_MASK);
        robot.delay(80);
        robot.mouseRelease(InputEvent.BUTTON1_DOWN_MASK);
    }

    private void appendLog(String s) {
        SwingUtilities.invokeLater(() -> {
            logArea.append(s + "\n");
            logArea.setCaretPosition(logArea.getDocument().getLength());
        });
    }

    public static void main(String[] args) throws AWTException {
        SwingUtilities.invokeLater(() -> {
            try {
                AutoClicker w = new AutoClicker();
                w.setVisible(true);
            } catch (AWTException e) {
                e.printStackTrace();
            }
        });
    }
}

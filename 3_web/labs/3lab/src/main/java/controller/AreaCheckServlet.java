package controller;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import model.PointResult;
import util.AreaChecker;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;


@WebServlet(name = "AreaCheckServlet", urlPatterns = "/check")
public class AreaCheckServlet extends HttpServlet {

    private static final double X_MIN = -4;
    private static final double X_MAX = 4;
    private static final double Y_MIN = -3;
    private static final double Y_MAX = 5;
    private static final int R_MIN = 1;
    private static final int R_MAX = 5;

    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse resp)
            throws ServletException, IOException {
        if (req.getAttribute("fromController") == null) {
            resp.sendError(HttpServletResponse.SC_NOT_FOUND);
            return;
        }

        long start = System.nanoTime();

        double x;
        double y;
        int r;
        try {
            r = parseRadius(req);
            x = parseCoord(req, "x", X_MIN, X_MAX);
            y = parseCoord(req, "y", Y_MIN, Y_MAX);

        } catch (IllegalArgumentException e) {
            req.getSession().setAttribute("error", e.getMessage());
            redirect(req, resp, "error");
            return;
        }

        boolean hit = AreaChecker.hit(x, y, r);
        PointResult result = new PointResult(x, y, r, hit, System.currentTimeMillis(),
                System.nanoTime() - start);

        HttpSession session = req.getSession();
        synchronized (session) {
            @SuppressWarnings("unchecked")
            List<PointResult> results = (List<PointResult>) session.getAttribute("results");
            if (results == null) {
                results = new ArrayList<>();
                session.setAttribute("results", results);
            }
            results.add(0, result);
            session.setAttribute("lastR", r);
            session.setAttribute("lastResult", result);
            session.removeAttribute("error");
        }

        redirect(req, resp, "result");
    }


    private static String notSet(String name) {
        return "r".equals(name)
                ? "Значение R не задано: без радиуса нельзя определить и проверить точку"
                : "Значение " + name.toUpperCase() + " не задано";
    }

    private static String single(HttpServletRequest req, String name) {
        String[] values = req.getParameterValues(name);
        if (values == null || values.length == 0) {
            throw new IllegalArgumentException("Значение " + name.toUpperCase() + " не задано");
        }
        if (values.length > 1) {
            throw new IllegalArgumentException("Параметр " + name.toUpperCase() + " должен быть один");
        }
        String v = values[0].trim().replace(',', '.');
        if (v.isEmpty()) {
            throw new IllegalArgumentException("Значение " + name.toUpperCase() + " не задано");
        }
        return v;
    }

    private static double parseCoord(HttpServletRequest req, String name,
                                         double min, double max) {
        String raw = single(req, name);
        String label = name.toUpperCase();
        if (!raw.matches("-?\\d{1,12}(\\.\\d{1,14})?")) {
            throw new IllegalArgumentException(label + " должен быть числом");
        }
        double v = Double.parseDouble(raw);
        if (v < min || v > max) {
            throw new IllegalArgumentException(label + " должен быть в диапазоне " + min + " … " + max);
        }
        return v;
    }

    private static int parseRadius(HttpServletRequest req) {
        String raw = single(req, "r");
        if (!raw.matches("\\d")) {
            throw new IllegalArgumentException("R должен быть целым числом от 1 до 5");
        }
        int r = Integer.parseInt(raw);
        if (r < R_MIN || r > R_MAX) {
            throw new IllegalArgumentException("R должен быть целым числом от 1 до 5");
        }
        return r;
    }

    private void redirect(HttpServletRequest req, HttpServletResponse resp, String page)
            throws IOException {
        resp.sendRedirect(req.getContextPath() + "/controller?page=" + page);
    }
}
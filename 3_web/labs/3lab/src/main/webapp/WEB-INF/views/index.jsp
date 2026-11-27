<%@ page contentType="text/html;charset=UTF-8" pageEncoding="UTF-8" %>
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Лабораторная работа №2</title>
    <link rel="stylesheet" href="${pageContext.request.contextPath}/css/style.css">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;700&family=EB+Garamond:wght@400;700&display=swap" rel="stylesheet">
</head>
<body>

<header class="header">
    <div class="headerName">Исаева Александра-Ирина Антоновна</div>
    <div class="headerInfo">
        <span class="headerItem">группа: P3309</span>
        <span class="headerItem">вариант: 34116</span>
    </div>
</header>

<main class="main">
    <div class="mainLayout">

        <div class="mainLeft">
            <section class="panel panelGraph">
                <h2 class="panelTitle">Область</h2>
                <div class="graph">
                    <canvas id="graph" class="graphCanvas" width="400" height="400"></canvas>
                </div>
                <p id="graphError" class="formError"></p>
            </section>

            <section class="panel panelForm">
                <h2 class="panelTitle">Параметры точки</h2>

                <form id="pointForm" class="form" method="get"
                      action="${pageContext.request.contextPath}/controller" novalidate>
                    <div class="formRow">
                        <span class="formLabel">Координата X:</span>
                        <div id="xChecks" class="checks">
                            <c:forEach begin="0" end="8" var="i">
                                <label class="checkOption"><input type="checkbox" name="x" value="${i - 4}"> ${i - 4}</label>
                            </c:forEach>
                        </div>
                        <span id="xError" class="formError"></span>
                    </div>

                    <div class="formRow">
                        <label for="yInput" class="formLabel">Координата Y:</label>
                        <input id="yInput" class="formInput" type="text" name="y"
                               maxlength="20" autocomplete="off" placeholder="-3 ... 5">
                        <span id="yError" class="formError"></span>
                    </div>

                    <div class="formRow">
                        <span class="formLabel">Радиус R:</span>
                        <div id="rChecks" class="checks">
                            <c:forEach begin="1" end="5" var="v">
                                <label class="checkOption"><input type="checkbox" name="r" value="${v}"
                                                                  <c:if test="${sessionScope.lastR == v}">checked</c:if>> ${v}</label>
                            </c:forEach>
                        </div>
                        <span id="rError" class="formError"></span>
                    </div>

                    <div class="formActions">
                        <button type="submit" id="submitBtn" class="btn btnPrimary">Проверить</button>
                    </div>
                </form>
            </section>
        </div>

        <section class="panel panelResults">
            <h2 class="panelTitle">Результаты проверок</h2>
            <div class="tableWrap">
                <table class="results">
                    <thead>
                    <tr>
                        <th>X</th>
                        <th>Y</th>
                        <th>R</th>
                        <th>Результат</th>
                        <th>Дата и время</th>
                        <th>Время работы, мкс</th>
                    </tr>
                    </thead>
                    <tbody>
                    <c:forEach items="${sessionScope.results}" var="p">
                        <tr>
                            <td>${p.x}</td>
                            <td>${p.y}</td>
                            <td>${p.r}</td>
                            <td class="${p.hit ? 'resultHit' : 'resultMiss'}">${p.hit ? 'Попадание' : 'Промах'}</td>
                            <td>${p.time}</td>
                            <td>${p.execMicros}</td>
                        </tr>
                    </c:forEach>
                    </tbody>
                </table>
            </div>
            <c:if test="${empty sessionScope.results}">
                <p class="resultsEmpty">Проверок пока не было</p>
            </c:if>
        </section>

    </div>
</main>

<script>
    window.POINTS = [
        <c:forEach items="${sessionScope.results}" var="p" varStatus="s">
        {x: ${p.x}, y: ${p.y}, r: ${p.r}, hit: ${p.hit}}<c:if test="${!s.last}">,</c:if>
        </c:forEach>
    ];
    window.CONTROLLER_URL = "${pageContext.request.contextPath}/controller";
    <%--window.HOME_URL = "${pageContext.request.contextPath}/";--%>
</script>
<script src="${pageContext.request.contextPath}/js/main.js"></script>
</body>
</html>

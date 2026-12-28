#pragma once

#include <QByteArray>
#include <QImage>
#include <QSize>
#include <QString>

class VectorToRaster final
{
public:
    [[nodiscard]] static QImage convert(
        const QByteArray &svg,
        const QSize &outputSize = {},
        QString *error = nullptr);

private:
    VectorToRaster() = delete;
};

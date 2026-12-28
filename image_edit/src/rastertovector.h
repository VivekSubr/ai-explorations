#pragma once

#include <QByteArray>
#include <QImage>
#include <QString>

class RasterToVector final
{
public:
    [[nodiscard]] static QByteArray convert(const QImage &image, QString *error = nullptr);

private:
    RasterToVector() = delete;
};

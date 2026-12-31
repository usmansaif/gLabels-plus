//  TestSettings.cpp
//
//  Copyright (C) 2019-2026  Jaye Evins <evins@snaught.com>
//
//  This file is part of gLabels-qt.
//
//  gLabels-qt is free software: you can redistribute it and/or modify
//  it under the terms of the GNU General Public License as published by
//  the Free Software Foundation, either version 3 of the License, or
//  (at your option) any later version.
//
//  gLabels-qt is distributed in the hope that it will be useful,
//  but WITHOUT ANY WARRANTY; without even the implied warranty of
//  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
//  GNU General Public License for more details.
//
//  You should have received a copy of the GNU General Public License
//  along with gLabels-qt.  If not, see <http://www.gnu.org/licenses/>.
//


#include "TestSettings.hpp"

#include "model/Settings.hpp"

#include <QSettings>
#include <QSignalSpy>
#include <QTemporaryDir>


QTEST_MAIN(TestSettings)

using namespace glabels::model;


void TestSettings::pruneRecentFileList()
{
        // Keep the user's real settings out of this test
        QTemporaryDir dir;
        QVERIFY( dir.isValid() );
        QSettings::setPath( QSettings::NativeFormat, QSettings::UserScope, dir.filePath( "config" ) );
        QCoreApplication::setOrganizationName( "glabels-test" );
        QCoreApplication::setApplicationName( "TestSettings" );
        Settings::init();

        QString present = dir.filePath( "present.glabels" );
        QString deleted = dir.filePath( "deleted.glabels" );
        QString offline = dir.filePath( "unplugged/label.glabels" );   // folder is missing too

        QFile file( present );
        QVERIFY( file.open( QIODevice::WriteOnly ) );
        file.close();

        Settings::addToRecentFileList( offline );
        Settings::addToRecentFileList( deleted );
        Settings::addToRecentFileList( present );

        QSignalSpy spy( Settings::instance(), &Settings::changed );

        Settings::pruneRecentFileList();
        QCOMPARE( Settings::recentFileList(), QStringList( { present, offline } ) );
        QCOMPARE( spy.count(), 1 );

        // Nothing left to remove: no change signal
        Settings::pruneRecentFileList();
        QCOMPARE( spy.count(), 1 );
}

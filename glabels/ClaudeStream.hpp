//  ClaudeStream.hpp
//
//  Copyright (C) 2026  gLabels Plus contributors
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

#ifndef ClaudeStream_hpp
#define ClaudeStream_hpp


#include <QJsonObject>
#include <QString>


namespace glabels
{

        ///
        /// Reading what Claude is writing before it has finished
        ///
        namespace ClaudeStream
        {
                /// The arguments of a tool call from the first part of their JSON.  A
                /// string that is still being written is included as far as it goes.
                /// Empty if the text stops at a place that can't be completed.
                QJsonObject partialArguments( const QString& json );

                /// The finished objects in the first part of an objects_xml argument, as
                /// an <Objects> element, and how many there are
                QString finishedObjects( const QString& partialXml, int* count );
        }

}


#endif // ClaudeStream_hpp

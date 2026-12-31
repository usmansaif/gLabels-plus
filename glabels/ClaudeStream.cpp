//  ClaudeStream.cpp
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

#include "ClaudeStream.hpp"

#include <QJsonDocument>
#include <QXmlStreamReader>


namespace glabels
{

        QJsonObject ClaudeStream::partialArguments( const QString& json )
        {
                // The end may be in the middle of an escape such as \n, \u00e9 or a
                // surrogate pair of two \u escapes: leave out as much as needed
                for ( int drop = 0; drop <= 12 && drop < json.size(); drop++ )
                {
                        const QString text = json.left( json.size() - drop );
                        for ( const char* end : { "", "}", "\"}" } )
                        {
                                const QJsonDocument doc = QJsonDocument::fromJson( ( text + end ).toUtf8() );
                                if ( doc.isObject() )
                                {
                                        return doc.object();
                                }
                        }
                }
                return {};
        }


        QString ClaudeStream::finishedObjects( const QString& partialXml, int* count )
        {
                *count = 0;
                QString source = partialXml.trimmed();
                if ( source.startsWith( "<?xml" ) )
                {
                        const int end = source.indexOf( "?>" );
                        source = end < 0 ? QString() : source.mid( end + 2 ).trimmed();
                }
                if ( !source.startsWith( "<Objects" ) )
                {
                        source.prepend( "<Objects>" );
                }

                QXmlStreamReader reader( source );
                int depth = 0;
                qint64 end = 0;
                while ( !reader.atEnd() )
                {
                        const auto token = reader.readNext();
                        if ( token == QXmlStreamReader::StartElement )
                        {
                                depth++;
                        }
                        else if ( token == QXmlStreamReader::EndElement && --depth == 1 )
                        {
                                end = reader.characterOffset();
                                ( *count )++;
                        }
                }
                return *count > 0 ? source.left( end ) + "</Objects>" : QString();
        }

}
